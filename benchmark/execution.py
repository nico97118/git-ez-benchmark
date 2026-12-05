"""Docker lifecycle, minimal mounts, native git-ez invocation and persistence."""
import json
import os
import shlex
import shutil
import struct
from pathlib import Path
from .common import (clean_env, dump, fingerprint, identifier, now, process, read,
                     redact, sha256)
from .workspace import prepare

DEFAULT_IMAGE = 'git-ez-benchmark:1'


def resolution_command(operation, check):
    command = ['/opt/git-ez', operation['type'], operation['target'], '--assume-yes']
    if check:
        command += ['--check', shlex.join(check)]
    return command


class Docker:
    def __init__(self, image=DEFAULT_IMAGE, requirements=None):
        self.image = image
        self.requirements = requirements or {}

    def inspect(self):
        result = process(['docker', 'image', 'inspect', self.image])
        if result['exit_code']:
            raise RuntimeError('Docker image unavailable: ' + result['stderr'])
        info = json.loads(result['stdout'])[0]
        return {'image': self.image, 'id': info['Id'], 'digests': info.get('RepoDigests', []),
                'architecture': info['Architecture'], 'os': info['Os']}

    def command(self, name, command, repo, mounts=(), network='none', env_names=()):
        args = ['docker', 'run', '--name', name, '--rm', '--pull=never', '--init',
                '--user', f'{os.getuid()}:{os.getgid()}', '--read-only',
                '--cap-drop=ALL', '--security-opt=no-new-privileges',
                '--pids-limit', str(self.requirements.get('pids', 256)),
                '--cpus', str(self.requirements.get('cpus', 2)),
                '--memory', str(self.requirements.get('memory', '1g')),
                '--tmpfs', '/tmp:rw,nosuid,nodev,size=256m', '--network', network,
                '--workdir', '/repository']
        for source, target, readonly in [(Path(repo), '/repository', False), *mounts]:
            source = Path(source).resolve(strict=True)
            if ',' in str(source) or target not in {'/repository', '/opt/git-ez', '/evaluation'}:
                raise ValueError('Invalid Docker mount')
            args += ['--mount', f'type=bind,src={source},dst={target}' + (',readonly' if readonly else '')]
        for key, value in clean_env().items():
            if key == 'PATH':
                value = '/usr/local/bin:/usr/bin:/bin'
            if key == 'HOME':
                value = '/tmp'
            args += ['--env', key + '=' + value]
        for key in env_names:
            args += ['--env', key]  # Value never appears in the Docker command line.
        args += ['--add-host', 'host.docker.internal:host-gateway', self.image, *command]
        return args

    def run(self, command, repo, mounts=(), network='none', credentials=None, timeout=60):
        name = identifier('ez-bench')
        credentials = credentials or {}
        args = self.command(name, command, repo, mounts, network, credentials)
        env = clean_env() | credentials
        try:
            result = process(args, env=env, timeout=timeout)
        finally:
            # Killing/interruption of the client does not stop its container.
            cleanup = process(['docker', 'rm', '-f', name], timeout=20)
        if cleanup['exit_code'] and 'No such container' not in cleanup['stderr']:
            # --rm may race with the explicit removal. Verify absence before reporting uncertainty.
            inspected = process(['docker', 'container', 'inspect', name], timeout=20)
            absent = inspected['exit_code'] != 0 and any(message in inspected['stderr'] for message in ['No such container', 'No such object'])
            if not absent:
                result['cleanup_error'] = cleanup['stderr']
        result['command'] = command
        return result


# All inspection of potentially modified repositories runs inside Docker too.
INSPECT = r'''
import json, subprocess, pathlib
p=pathlib.Path('/repository')
def g(*a):
 r=subprocess.run(['git','-c','core.fsmonitor=false','-c','core.hooksPath=/dev/null',*a],capture_output=True,text=True)
 if r.returncode: raise RuntimeError(r.stderr)
 return r.stdout.strip()
refs=dict(x.split(' ',1) for x in g('for-each-ref','--format=%(refname) %(objectname)').splitlines())
print(json.dumps({'head':g('rev-parse','HEAD'),'branch':g('rev-parse','--abbrev-ref','HEAD'), 'refs':refs,
 'status':g('status','--porcelain=v1','--untracked-files=all'),'unmerged':g('ls-files','-u'),
 'unfinished':[x for x in ['MERGE_HEAD','rebase-merge','rebase-apply','CHERRY_PICK_HEAD'] if (p/'.git'/x).exists()],
 'parents':g('show','-s','--format=%P','HEAD').split(), 'git_version':g('--version')}))
'''


def inspect_repository(docker, repo):
    result = docker.run(['python3', '-c', INSPECT], repo)
    if result['exit_code'] or result['timeout']:
        raise RuntimeError('Repository inspection failed: ' + result['stderr'])
    return json.loads(result['stdout'])


def binary_metadata(path, architecture):
    path = Path(path).resolve(strict=True)
    content = path.read_bytes()
    if not os.access(path, os.X_OK):
        raise ValueError('git-ez executable must have execute permission')
    if content[:4] == b'\x7fELF':
        if len(content) < 20 or content[5] not in {1, 2}:
            raise ValueError('Invalid ELF header')
        endian = '<' if content[5] == 1 else '>'
        machine = struct.unpack(endian + 'H', content[18:20])[0]
        expected = {'arm64': 183, 'amd64': 62}.get(architecture)
        if machine != expected:
            raise ValueError(f'ELF architecture mismatch: {machine} versus {architecture}')
        kind = 'ELF'
    elif content.startswith(b'#!'):
        kind = 'script'  # Explicit deterministic fixtures or wrapper, never a substituted binary.
    else:
        raise ValueError('Docker requires a Linux ELF binary or Linux-compatible script; macOS binaries cannot run')
    return path, {'sha256': sha256(path), 'kind': kind, 'architecture': architecture}


def configure(docker, repo, profile):
    values = {'provider': profile['provider'], 'model': profile['model']}
    if 'endpoint' in profile:
        values['endpoint'] = profile['endpoint']
    values['apiKeyEnv'] = profile.get('credential_env', 'BENCH_NO_CREDENTIAL')
    values.update(profile.get('settings', {}))
    # Pass public configuration using argv, not a shell or global configuration.
    code = "import subprocess,json,sys\nfor k,v in json.loads(sys.argv[1]).items():\n subprocess.run(['git','config','ez.'+k,v],check=True)"
    values = {k: (json.dumps(v, separators=(',', ':')) if not isinstance(v, str) else v) for k, v in values.items()}
    result = docker.run(['python3', '-c', code, json.dumps(values)], repo)
    if result['exit_code']:
        raise RuntimeError('Profile configuration failed: ' + result['stderr'])




SECRET_SCAN = r'''
import os, pathlib, subprocess, sys
secrets=[os.environ[k].encode() for k in sys.argv[1:] if os.environ.get(k)]
def contains(data): return any(secret in data for secret in secrets)
for p in pathlib.Path('/repository').rglob('*'):
 if p.is_file() and not p.is_symlink() and contains(p.read_bytes()):
  print('contaminated'); raise SystemExit(1)
# Native cat-file includes unreachable and packed objects, not just visible refs.
listing=subprocess.run(['git','cat-file','--batch-all-objects','--batch-check=%(objectname)'],capture_output=True,check=True)
for oid in listing.stdout.splitlines():
 data=subprocess.run(['git','cat-file','-p',oid.decode()],capture_output=True,check=True).stdout
 if contains(data): print('contaminated'); raise SystemExit(1)
print('clean')
'''

def _run(root, directory, data, op, profile, campaign=None, timeout=None, output_parent=None, run_id=None, reference=None):
    result_root = Path(root) / 'results'
    result_root.mkdir(exist_ok=True)
    run_id = run_id or identifier('run')
    output = (Path(output_parent) if output_parent else result_root) / run_id
    output.parent.mkdir(parents=True, exist_ok=True)
    output.mkdir()
    envspec = data.get('environment', {})
    docker = Docker(envspec.get('image', DEFAULT_IMAGE), envspec)
    metadata = {'schema_version': 1, 'id': run_id, 'created': now(), 'scenario': data,
                'operation': op, 'profile': profile, 'campaign': campaign, 'isolated': True,
                'scenario_fingerprint': fingerprint(directory),
                'evaluation_fingerprint': fingerprint(Path(directory) / 'evaluation'),
                'benchmark_fingerprint': fingerprint(Path(__file__).parent),
                'initial': {}, 'environment': {}, 'executable': {}}
    if reference:
        from .contracts import evaluation_revision
        metadata['reference'] = reference
        metadata['evaluation_revision'] = evaluation_revision(root)
    credential_name = profile.get('credential_env')
    credentials = {credential_name: os.environ[credential_name]} if credential_name and credential_name in os.environ else {}
    secrets = list(credentials.values())
    dump(output / 'metadata.json', redact(metadata, secrets))
    repo = None
    resolution = None
    final = None
    audit_before = {'error': 'Execution did not reach audit discovery'}
    try:
        if credential_name and not credentials:
            raise ValueError(f'Missing credential environment variable: {credential_name}')
        workspace, repo, initial = prepare(root, directory, data, op)
        metadata['initial'] = initial
        metadata['environment'] = docker.inspect()
        docker.image = metadata['environment']['id']
        executable, binary = binary_metadata(profile['executable'], metadata['environment']['architecture'])
        if reference:
            from .contracts import initial_identity
            if initial_identity(initial) != initial_identity(reference['initial']) or fingerprint(directory) != reference['scenario_fingerprint']:
                raise ValueError('Prepared repository or scenario changed since preflight')
            if any(metadata['environment'].get(k) != reference['resolution_image'][k] for k in ('id', 'architecture', 'os')):
                raise ValueError('Resolution image changed since preflight')
        mounted = [(executable, '/opt/git-ez', True)]
        version = docker.run(['/opt/git-ez', '--version'], repo, mounted)
        if version['exit_code']:
            raise RuntimeError('Selected executable --version failed: ' + version['stderr'])
        metadata['executable'] = binary | {'version': version['stdout'].strip() or version['stderr'].strip()}
        if reference and {k: metadata['executable'][k] for k in ('version', 'sha256')} != reference['executable']:
            raise ValueError('Executable identity changed since preflight')
        configure(docker, repo, profile)
        # Refresh host-created index stat data using the container's filesystem view.
        refreshed = docker.run(['git', 'update-index', '--really-refresh'], repo)
        if refreshed['exit_code'] or refreshed['timeout']:
            raise RuntimeError('Fresh repository index refresh failed: ' + refreshed['stderr'])
        command = resolution_command(op, profile.get('check'))
        effective_timeout = timeout or profile.get('timeout') or data.get('timeouts', {}).get('resolution', 300)
        from .audit import snapshot
        audit_before = snapshot(repo)
        resolution = docker.run(command, repo, mounted, network=profile.get('network', 'bridge'), credentials=credentials, timeout=effective_timeout)
        resolution['timeout_seconds'] = effective_timeout
        metadata['environment']['limits'] = {k: envspec.get(k, v) for k, v in {'cpus': 2, 'memory': '1g', 'pids': 256}.items()}
        metadata['environment']['network'] = profile.get('network', 'bridge')
        if sha256(executable) != binary['sha256']:
            raise RuntimeError('Executable changed during execution')
        resolution['metrics'] = {key: None for key in ['llm_requests', 'conflicts', 'input_tokens', 'output_tokens', 'cost', 'retries']}
        resolution['failure_origin'] = 'unavailable' if resolution['exit_code'] else None
        resolution['metrics_note'] = 'Public audit metrics retain per-field coverage; HTTP request counts, provider retries and cost remain unavailable.'
        resolution = redact(resolution, secrets)
        dump(output / 'resolution.json', resolution)
        (output / 'stdout.log').write_text(resolution['stdout'])
        (output / 'stderr.log').write_text(resolution['stderr'])
        dump(output / 'git-state-before.json', initial)
        final = inspect_repository(docker, repo)
        dump(output / 'git-state-after.json', redact(final, secrets))
        metadata['environment']['git_version'] = final['git_version']
        diff = docker.run(['git', '--no-pager', 'diff', '--no-ext-diff', initial['head']], repo)
        (output / 'resolution.diff').write_text(redact(diff['stdout'], secrets))
        metadata['resolution'] = {k: v for k, v in resolution.items() if k not in {'stdout', 'stderr'}}
        from .evaluation import classify
        metadata['status'] = classify(resolution, None)
    except KeyboardInterrupt:
        metadata['status'] = 'INFRASTRUCTURE_ERROR'
        metadata['execution_error'] = 'Interrupted by user'
        dump(output / 'error.json', {'error': 'Interrupted by user; partial repository retained'})
        raise
    except Exception as error:
        metadata['status'] = 'INFRASTRUCTURE_ERROR'
        metadata['execution_error'] = redact(str(error), secrets)
        dump(output / 'error.json', {'error': redact(str(error), secrets)})
    finally:
        try:
            if repo is not None and repo.exists():
                # Sanitize and verify artifacts on every exit path, including interruption.
                from .audit import collect, consistency, observation
                try:
                    observed = collect(audit_before, repo, output / 'journals', secrets)
                except Exception:
                    observed = observation('collection_error', 'Audit import failed; external result retained')
                if resolution is not None:
                    observed['consistency_diagnostics'] = consistency(observed, resolution, final, op, profile=profile)
                    resolution['audit'] = observed
                    from .metrics import failure_origin, legacy_metrics
                    try:
                        resolution['failure_origin'] = failure_origin(resolution)
                        resolution['metrics'] = legacy_metrics(resolution)
                    except Exception:
                        resolution['audit'] = observation('collection_error', 'Audit metric normalization failed')
                        resolution['failure_origin'] = 'unknown' if resolution['exit_code'] else None
                        resolution['metrics'] = legacy_metrics(resolution)
                    resolution = redact(resolution, secrets)
                    dump(output / 'resolution.json', resolution)
                    metadata['resolution'] = {k: v for k, v in resolution.items() if k not in {'stdout', 'stderr'}}
                try:
                    if secrets:
                        scan = docker.run(['python3', '-c', SECRET_SCAN, *credentials], repo, credentials=credentials)
                        if scan['exit_code'] or scan['timeout'] or scan['stdout'].strip() != 'clean':
                            raise RuntimeError('Credential detected or scan unavailable; repository artifact withheld')
                except Exception as error:
                    shutil.rmtree(repo)
                    metadata['status'] = 'INFRASTRUCTURE_ERROR'
                    metadata['execution_error'] = redact(str(error), secrets)
                    dump(output / 'error.json', {'error': redact(str(error), secrets)})
                if repo.exists():
                    shutil.move(str(repo), output / 'repository')
        finally:
            from .outcomes import execution_status, recorded_execution
            metadata['execution_status'] = execution_status(resolution or {'exit_code': 125}, recorded_execution(metadata))
            dump(output / 'metadata.json', redact(metadata, secrets))
    if metadata['status'] not in {'INFRASTRUCTURE_ERROR'} and (output / 'repository').exists():
        from .evaluation import evaluate
        evaluation = evaluate(root, output, directory, data, reference=reference)
        metadata['evaluation_status'] = evaluation['evaluation_status']
        metadata['status'] = evaluation['status']
        dump(output / 'metadata.json', redact(metadata, secrets))
    return output


def run(root, directory, data, op, profile, campaign=None, timeout=None, *, context=None, output_parent=None, run_id=None):
    """A single run is a one-case (non-comparative) campaign, using the same storage."""
    from .storage import allocate_campaign
    from .preparation import preflight
    if context is None:
        try:
            context = preflight(root, {profile['name']: profile}, timeout, selected=(directory, data, op))
        except Exception as error:
            # No resolution was invoked; preserve an explicit unclassified infrastructure result.
            output = Path(root) / 'results/unclassified' / identifier('run')
            output.mkdir(parents=True)
            dump(output / 'metadata.json', redact({'schema_version': 1, 'id': output.name, 'scenario': data,
                 'operation': op, 'profile': profile, 'initial': {}, 'created': now(), 'isolated': True,
                 'scenario_fingerprint': fingerprint(directory), 'evaluation_fingerprint': fingerprint(Path(directory) / 'evaluation'),
                 'environment': {}, 'executable': {}, 'status': 'INFRASTRUCTURE_ERROR',
                 'execution_status': 'INFRASTRUCTURE_ERROR', 'execution_error': redact(str(error))}))
            dump(output / 'error.json', {'error': redact(str(error))})
            return output
        row = {'scenario': data['id'], 'difficulty': data['difficulty'], 'operation': op['id'],
               'operation_type': op['type'], 'profile': profile['name'], 'repetition': 1}
        path, record = allocate_campaign(context, {'name': 'individual-run'}, {profile['name']: profile}, [row])
        # A one-case debug run must never become comparative even for a one-case corpus.
        record['comparative'] = False
        run_id = identifier('run')
        record['runs'] = [{'matrix_index': 0, 'id': run_id, 'path': 'runs/' + run_id}]
        dump(path / 'campaign.json', redact(record))
        campaign, output_parent = path.name, path / 'runs'
    case = next(c for c in context['corpus']['cases'] if (c['scenario'], c['operation']['id']) == (data['id'], op['id']))
    reference = case | {'executable': {k: context['binaries'][profile['name']][k] for k in ('version', 'sha256')},
                        'evaluation_revision': context['corpus']['evaluation_revision'],
                        'evaluation_contract': context['corpus']['evaluation_contract']}
    return _run(root, directory, data, op, profile, campaign, timeout, output_parent, run_id, reference)
