"""Pinned public execution-summary consumer. Detailed events are never interpreted."""
import hashlib
import json
import os
from pathlib import Path
import stat

import jsonschema

from .common import dump, git, identifier, read, redact

VENDOR = Path(__file__).resolve().parent.parent / 'schemas/vendor/git-ez'
PROVENANCE = read(VENDOR / 'provenance.json')
SCHEMA_BYTES = (VENDOR / 'execution-summary-v1.schema.json').read_bytes()
if hashlib.sha256(SCHEMA_BYTES).hexdigest() != PROVENANCE['sha256']:
    raise RuntimeError('Vendored git-ez audit schema fingerprint mismatch')
SCHEMA = json.loads(SCHEMA_BYTES)
VALIDATOR = jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker())
TOKENS = ('input_tokens', 'output_tokens', 'total_tokens', 'reasoning_tokens', 'cached_input_tokens', 'cache_write_tokens')
STATES = ('valid', 'missing', 'legacy', 'incomplete', 'invalid', 'unsupported', 'ambiguous', 'discovery_error', 'collection_error')
MAX_BYTES = 256 * 1024 * 1024
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_FILES = 10000


def observation(state='missing', diagnostic=None):
    return {'state': state, 'outer_schema_version': None, 'summary_schema_version': None,
            'provenance': PROVENANCE.copy(), 'summary': None,
            'diagnostics': [diagnostic] if diagnostic else [], 'artifacts': []}


def _directory(path):
    # Every directory component is opened with no-follow; model-created symlinks
    # never permit unrelated host files to be read, including through a parent.
    path = Path(path).absolute()
    fd = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def snapshot(repo):
    try:
        common = Path(git(repo, 'rev-parse', '--path-format=absolute', '--git-common-dir'))
        if common != (Path(repo) / '.git').resolve():
            raise ValueError('Common Git directory outside the managed standalone repository')
        return {'common': str(common), 'ids': _run_ids(common)}
    except Exception:
        return {'error': 'Cannot safely snapshot common Git audit directory'}


def _run_ids(common):
    try:
        fd = _directory(Path(common) / 'ez/runs')
    except FileNotFoundError:
        return []
    try:
        names = sorted(os.listdir(fd))
        for name in names:
            if not stat.S_ISDIR(os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode):
                raise ValueError('Audit run entry is not a real directory')
        return names
    finally:
        os.close(fd)


def _files(base):
    """Bounded descriptor-relative traversal; no symlinks, devices or hard links."""
    total = count = 0
    def walk(fd, prefix=''):
        nonlocal total, count
        for name in sorted(os.listdir(fd)):
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            relative = prefix + name
            if stat.S_ISDIR(info.st_mode):
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                try:
                    yield from walk(child, relative + '/')
                finally:
                    os.close(child)
            elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                count += 1
                if count > MAX_FILES or info.st_size > MAX_FILE_BYTES or total + info.st_size > MAX_BYTES:
                    raise ValueError('Audit retention size limit exceeded')
                handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
                try:
                    opened = os.fstat(handle)
                    if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or (info.st_dev, info.st_ino) != (opened.st_dev, opened.st_ino):
                        raise ValueError('Audit entry changed during collection')
                    chunks = []
                    length = 0
                    while chunk := os.read(handle, min(65536, MAX_FILE_BYTES + 1 - length)):
                        length += len(chunk)
                        if length > MAX_FILE_BYTES or total + length > MAX_BYTES:
                            raise ValueError('Audit retention size limit exceeded')
                        chunks.append(chunk)
                    total += length
                    yield relative, b''.join(chunks)
                finally:
                    os.close(handle)
            else:
                raise ValueError('Unsafe audit entry (symlink, hard link or special file)')
    fd = _directory(base)
    try:
        yield from walk(fd)
    finally:
        os.close(fd)


def retain(repo, destination, secrets=()):
    """Preserve detailed evidence under the existing confidentiality policy.

    Raw UTF-8 bytes are unchanged when sanitization makes no changes. Binary
    artifacts remain omitted; a credential-bearing original cannot be published.
    """
    for name in ('ez', 'git-ez'):
        base = Path(repo) / '.git' / name
        try:
            files = _files(base)
            for relative, raw in files:
                target = Path(destination) / name / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    sanitized = redact(raw.decode('utf-8'), secrets).encode('utf-8')
                except UnicodeDecodeError:
                    target.with_suffix(target.suffix + '.omitted').write_text('Binary audit artifact omitted\n')
                    continue
                target.write_bytes(sanitized)
                if sanitized != raw:
                    # Update only a verified regular source; never follow an arbitrary path.
                    parent = _directory(base / Path(relative).parent)
                    try:
                        fd = os.open(Path(relative).name, os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW, dir_fd=parent)
                        try:
                            os.write(fd, sanitized)
                        finally:
                            os.close(fd)
                    finally:
                        os.close(parent)
        except FileNotFoundError:
            continue


def _project(definition, value):
    """Allowlist documented fields, ignoring forward-compatible unknown data."""
    if '$ref' in definition:
        definition = SCHEMA['$defs'][definition['$ref'].split('/')[-1]]
    if isinstance(value, dict):
        if 'properties' in definition:
            return {k: _project(d, value[k]) for k, d in definition['properties'].items() if k in value}
        return {k: _project(SCHEMA['$defs']['Metric'], value[k]) for k in TOKENS if k in value}
    if isinstance(value, list):
        return [_project(definition.get('items', {}), v) for v in value]
    # Nullable objects use oneOf; recurse through the non-null object branch.
    return value


def _summary(summary):
    VALIDATOR.validate(summary)
    # The public schema intentionally permits future optional fields. The public
    # report must not echo those or unrelated outer audit fields.
    result = _project(SCHEMA['$defs']['Summary'], summary)
    failure = summary['outcome']['failure']
    if failure is not None:
        result['outcome']['failure'] = {k: failure[k] for k in ('category', 'code', 'stage', 'retryable')}
    def nonnegative(value):
        if isinstance(value, dict):
            for k, v in value.items():
                if k != 'exit_code':
                    nonnegative(v)
        elif isinstance(value, list):
            for v in value:
                nonnegative(v)
        elif isinstance(value, int) and not isinstance(value, bool) and not 0 <= value <= 2**63 - 1:
            raise ValueError('Counter or duration outside native signed 64-bit range')
    nonnegative(result)
    calls = result['llm']['model_calls']
    if result['llm']['failed_model_calls'] > calls:
        raise ValueError('Failed model calls exceed observations')
    for metric in result['llm']['usage'].values():
        if metric['calls'] > calls:
            raise ValueError('Usage contributing calls exceed model observations')
        if metric['status'] == 'complete' and metric['calls'] != calls:
            raise ValueError('Complete usage does not cover all observations')
        if metric['status'] == 'partial' and not 0 < metric['calls'] < calls:
            raise ValueError('Invalid partial usage coverage')
        if metric['status'] in {'unavailable', 'not_applicable'} and metric['calls']:
            raise ValueError('Unavailable usage cannot have contributing observations')
        if calls == 0 and metric['status'] == 'complete' and metric['value'] != 0:
            raise ValueError('Zero model observations require known-zero usage')
    # Cost is explicitly unavailable in this pinned implementation. Never import
    # guessed billing metadata merely because the extensible schema permits it.
    cost = result['llm']['cost']
    if cost != {'status': 'unavailable', 'amount': None, 'currency': None, 'source': None}:
        raise ValueError('Provider cost unsupported by the pinned contract')
    return result


def parse_run(raw):
    result = observation()
    try:
        def unique_object(pairs):
            value = {}
            for key, item in pairs:
                if key in value:
                    raise ValueError('Duplicate JSON key')
                value[key] = item
            return value
        def invalid_constant(value):
            raise ValueError('Non-JSON numeric literal')
        data = json.loads(raw, object_pairs_hook=unique_object, parse_constant=invalid_constant)
        if not isinstance(data, dict):
            raise ValueError('Audit must be an object')
        result['outer_schema_version'] = data.get('schema_version') if type(data.get('schema_version')) is int else None
        if result['outer_schema_version'] != 4:
            result.update(state='unsupported', diagnostics=['Unsupported outer audit schema'])
            return result
        if 'execution_summary' not in data:
            result['state'] = 'incomplete' if data.get('status') == 'running' or not data.get('finished_at') else 'legacy'
            result['diagnostics'] = ['No finalized public execution summary; legacy running is not a liveness signal']
            return result
        summary = data['execution_summary']
        if not isinstance(summary, dict):
            raise ValueError('Summary must be an object')
        version = summary.get('schema_version')
        result['summary_schema_version'] = version if type(version) is int else None
        if type(version) is int and version != 1:
            result.update(state='unsupported', diagnostics=['Unsupported public summary schema'])
            return result
        projected = _summary(summary)
        if not isinstance(data.get('id'), str) or projected['execution_id'] != data['id']:
            raise ValueError('Execution ID does not match outer audit ID')
        result.update(state='valid', summary=projected)
    except (ValueError, TypeError, jsonschema.ValidationError):
        # Do not echo exception messages: they can contain rejected private values.
        result.update(state='invalid', summary=None, diagnostics=['Malformed or semantically invalid execution summary'])
    return result


def collect(before, repo, destination, secrets=()):
    if before.get('error'):
        return observation('discovery_error', before['error'])
    try:
        current = _run_ids(before['common'])
    except Exception:
        return observation('discovery_error', 'Cannot safely enumerate audit run directories')
    new = sorted(set(current) - set(before['ids']))
    result = observation()
    if not new:
        if current:
            result['diagnostics'].append('Pre-existing audit directories ignored; no new audit')
        return result
    if len(new) > 1:
        result = observation('ambiguous', 'Multiple new audit directories; none selected')
    else:
        # Read only the newly attributed run, never the latest timestamp.
        try:
            files = dict(_files(Path(before['common']) / 'ez/runs' / new[0]))
            if 'run.json' not in files:
                result = observation('incomplete', 'New audit directory has no run.json')
            else:
                result = parse_run(files['run.json'])
                if result['state'] == 'valid' and result['summary']['execution_id'] != new[0]:
                    result = observation('invalid', 'Audit execution ID does not match new directory')
        except Exception:
            result = observation('collection_error', 'Cannot safely read new audit artifacts')
    try:
        retain(repo, destination, secrets)
    except Exception:
        result = observation('collection_error', 'Detailed audit collection failed; unsafe or unreadable entry')
    result['artifacts'] = ['ez/runs/' + name + '/run.json' for name in new if (Path(destination) / 'ez/runs' / name / 'run.json').is_file()]
    return redact(result, secrets)


def consistency(audit, resolution, git_state=None, operation=None, verified_integration=None, profile=None):
    if not audit or audit.get('state') != 'valid':
        return []
    summary = audit['summary']
    diagnostics = []
    if resolution.get('timeout'):
        diagnostics.append('External timeout: summary may predate forced termination')
    if summary['outcome']['exit_code'] != resolution.get('exit_code'):
        diagnostics.append('Audit and externally observed exit codes disagree')
    if operation and summary['operation']['type'] != operation['type']:
        diagnostics.append('Audit operation differs from benchmark operation')
    if git_state is not None and summary['outcome']['integration_completed'] and (git_state.get('unfinished') or git_state.get('unmerged')):
        diagnostics.append('Audit claims completed integration but external Git state is unfinished')
    if profile:
        for field, key in [('provider', 'provider'), ('configured_model', 'model')]:
            if key in profile and summary['model'][field] != profile[key]:
                diagnostics.append('Audit configured ' + key + ' differs from execution profile')
    if verified_integration is not None and summary['outcome']['integration_completed'] != verified_integration:
        diagnostics.append('Audit and independent Git integration checks disagree')
    return diagnostics


def reimport(output):
    """Append a new import from retained evidence, never rewrite evaluations."""
    output = Path(output).resolve()
    records = output / 'audit-imports'
    records.mkdir(exist_ok=True)
    destination = records / identifier('audit')
    destination.mkdir()
    source = output / 'journals/ez/runs'
    try:
        ids = _run_ids(output / 'journals')  # Same documented ez/runs layout.
        # A recorded original attribution is stronger than a later guess across
        # retained stale directories. It must still identify an existing entry.
        original = read(output / 'resolution.json') if (output / 'resolution.json').exists() else {}
        artifacts = (original.get('audit') or {}).get('artifacts', [])
        if len(artifacts) == 1:
            parts = Path(artifacts[0]).parts
            if len(parts) == 4 and parts[:2] == ('ez', 'runs') and parts[3] == 'run.json' and parts[2] in ids:
                ids = [parts[2]]
        if len(ids) == 1:
            files = dict(_files(source / ids[0]))
            result = parse_run(files['run.json']) if 'run.json' in files else observation('incomplete')
            if result['state'] == 'valid' and result['summary']['execution_id'] != ids[0]:
                result = observation('invalid', 'Retained execution ID does not match directory')
            result['artifacts'] = ['ez/runs/' + ids[0] + '/run.json'] if 'run.json' in files else []
        elif ids:
            result = observation('ambiguous', 'Historical evidence has multiple candidates; original snapshot unavailable')
        else:
            result = observation('missing')
    except Exception:
        result = observation('collection_error', 'Cannot safely import retained evidence')
    result['historical'] = True
    dump(destination / 'audit.json', result)
    dump(output / 'latest-audit.json', {'id': destination.name})
    return result
