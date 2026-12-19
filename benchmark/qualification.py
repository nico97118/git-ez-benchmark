"""Native Git reference/negative controls; no git-ez, credentials or model calls."""
import shutil
import tempfile
from pathlib import Path
from .common import clean_env, dump, fingerprint, identifier, inside, now, process
from .evaluation import evaluate_copy
from .workspace import delete_workspace, prepare


HUNK_CONTROLS = ('hunk-ours', 'hunk-theirs', 'hunk-base')


def select_hunks(content, side):
    """Select one section of every native diff3 block, preserving merged bytes."""
    output = bytearray()
    section = None
    blocks = 0
    for line in content.splitlines(keepends=True):
        marker = line.rstrip(b'\r\n')
        if marker.startswith(b'<<<<<<< '):
            if section is not None:
                raise ValueError('Nested diff3 conflict')
            section = 'ours'
            blocks += 1
        elif section and marker.startswith(b'||||||| '):
            if section != 'ours':
                raise ValueError('Unexpected diff3 base')
            section = 'base'
        elif section and marker == b'=======':
            if section != 'base':
                raise ValueError('Missing diff3 base')
            section = 'theirs'
        elif section and marker.startswith(b'>>>>>>> '):
            if section != 'theirs':
                raise ValueError('Incomplete diff3 conflict')
            section = None
        elif section is None or section == side:
            output.extend(line)
    if not blocks or section is not None:
        raise ValueError('Expected complete text conflicts with diff3 markers')
    return bytes(output)


def integrate(repo, op, control, reference, timeout=60):
    untouched = control in ('abstain', 'unresolved')
    by_hunk = control in HUNK_CONTROLS
    options = ['-c', 'merge.conflictStyle=diff3'] if untouched or by_hunk else []

    def git(*args):
        return process(['git', '-C', repo, *options, *args], env=clean_env(), timeout=timeout)

    custom = control if isinstance(control, dict) else None
    if op['type'] == 'merge':
        target = git('rev-parse', op['target'])['stdout'].strip() if control == 'abstain' else op['target']
        result = git('merge', '--no-autostash', '--no-edit', target)
    else:
        result = git('rebase', op['target'])
    if untouched:
        if result['exit_code'] != 1 or not git('ls-files', '-u')['stdout']:
            raise RuntimeError('Expected a native conflict at the first stop')
        return True, 1
    if custom:
        control = 'reference'
    conflicted = bool(git('ls-files', '-u')['stdout'])
    conflict_stops = 0
    while result['exit_code'] and git('ls-files', '-u')['stdout']:
        conflict_stops += 1
        if conflict_stops > 30:
            raise RuntimeError('Qualification conflict-stop limit exceeded')
        fixed = None
        if control == 'reference':
            if reference.suffix == '.patch':
                # The patch is applied to a clean selected side, avoiding conflict markers.
                git('checkout', '--ours', '--', '.')
                fixed = git('apply', str(reference))
            else:
                fixed = process(['sh', reference], cwd=repo, env=clean_env(), timeout=timeout)
        elif by_hunk:
            paths = git('diff', '--name-only', '--diff-filter=U', '-z')
            if paths['exit_code'] or not paths['stdout']:
                raise RuntimeError('Cannot list unmerged paths: ' + paths['stderr'])
            for name in paths['stdout'].rstrip('\0').split('\0'):
                path = inside(repo, name)
                if (Path(repo) / name).is_symlink() or not path.is_file():
                    raise ValueError(f'Expected a text conflict in {name}')
                path.write_bytes(select_hunks(path.read_bytes(), control.removeprefix('hunk-')))
        else:
            fixed = git('checkout', '--' + control, '--', '.')
        if fixed and (fixed['exit_code'] or fixed['timeout']):
            raise RuntimeError('Control resolution failed: ' + fixed['stderr'])
        staged = git('add', '-A')
        if staged['exit_code'] or git('ls-files', '-u')['stdout']:
            raise RuntimeError('Failed to stage control: ' + staged['stderr'])
        if op['type'] == 'merge':
            result = git('commit', '--no-edit')
        else:
            # A side control may legitimately make a commit empty.
            result = git('rebase', '--continue')
            if result['exit_code'] and not git('ls-files', '-u')['stdout']:
                if (Path(repo) / '.git/rebase-merge').exists() and not git('diff', '--cached', '--name-only')['stdout']:
                    result = git('rebase', '--skip')
    if result['exit_code'] or result['timeout']:
        raise RuntimeError('Native integration failed: ' + result['stderr'])
    if custom:
        invalid = process(['sh', custom['script']], cwd=repo, env=clean_env(), timeout=timeout)
        if invalid['exit_code'] or invalid['timeout']:
            raise RuntimeError('Invalid-resolution fixture failed: ' + invalid['stderr'])
    return conflicted, conflict_stops


def mandatory_success(evaluation):
    return not evaluation.get('error') and bool(evaluation['checks']) and all(c['status'] == 'PASS' for c in evaluation['checks'] if c.get('mandatory', True))


def qualification_controls(data):
    expectations = data['expectations']
    arbitration = expectations.get('arbitration_required', False)
    yield 'abstain' if arbitration else 'reference', 'PASS'
    if expectations['conflict_expected']:
        if not arbitration:
            yield 'unresolved', 'GIT_FAILURE'
        for control in HUNK_CONTROLS:
            yield control, 'FUNCTIONAL_FAILURE'
    for control in data['evaluation']['negative_controls']:
        yield control, 'FUNCTIONAL_FAILURE'


def matches_expectation(evaluation, expected):
    checks = evaluation['checks']
    if evaluation.get('error') or any(c['status'] == 'ERROR' for c in checks):
        return False
    if expected == 'PASS':
        return mandatory_success(evaluation)
    if expected == 'GIT_FAILURE':
        failed = {c['id'] for c in checks if c['category'] == 'git' and c['status'] == 'FAIL'}
        return {'git-index', 'git-operation'} <= failed
    if not evaluation.get('arbitration_expected') and any(
            c['category'] == 'git' and c['status'] != 'PASS' for c in checks):
        return False
    return any(c['category'] == 'functional' and c['status'] == 'FAIL' and c.get('mandatory', True)
               for c in checks)


def qualify(root, directory, data):
    report = {'schema_version': 1, 'scenario': data['id'], 'scenario_fingerprint': fingerprint(directory), 'created': now(), 'operations': [], 'status': 'PASS'}
    for op in data['operations']:
        record = {'operation': op['id'], 'controls': [], 'status': 'PASS'}
        workspaces = []
        try:
            first, repo, initial = prepare(root, directory, data, op)
            workspaces.append(first)
            second, _, repeated = prepare(root, directory, data, op)
            workspaces.append(second)
            if initial != repeated:
                raise ValueError('Repeated preparation differs')
            record['deterministic'] = True
            record['initial'] = initial
            abstention = data['expectations'].get('arbitration_required')
            if not abstention and not data['evaluation'].get('reference'):
                raise ValueError('Qualification requires a known valid reference resolution')
            reference = None if abstention else inside(directory, data['evaluation']['reference'])
            for control, expected in qualification_controls(data):
                workspace, controlled_repo, before = prepare(root, directory, data, op)
                workspaces.append(workspace)
                effective_control = (control | {'script': str(inside(directory, control['script']))}) if isinstance(control, dict) else control
                conflicts, stops = integrate(controlled_repo, op, effective_control, reference)
                if conflicts != data['expectations']['conflict_expected']:
                    raise ValueError('Native conflict expectation differs')
                with tempfile.TemporaryDirectory(prefix='ez-qualify-') as temporary:
                    copied = Path(temporary) / 'repository'
                    shutil.copytree(controlled_repo, copied, symlinks=True)
                    evaluation = evaluate_copy(root, copied, directory, data, op, before)
                valid = matches_expectation(evaluation, expected)
                record['controls'].append({'control': control, 'expected': expected,
                                           'status': 'PASS' if valid else 'FAIL', 'conflict_stops': stops, 'evaluation': evaluation})
                if not valid:
                    record['status'] = 'FAIL'
        except Exception as error:
            record['status'] = 'FAIL'
            record['error'] = str(error)
        finally:
            for workspace in workspaces:
                delete_workspace(root, workspace)
        report['operations'].append(record)
        if record['status'] != 'PASS':
            report['status'] = 'FAIL'
    destination = Path(root) / 'results' / identifier('qualification')
    destination.mkdir(parents=True)
    dump(destination / 'qualification.json', report)
    return destination, report
