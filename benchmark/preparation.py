"""Resolve experiment references before execution, independently of result storage."""
import tempfile
from pathlib import Path
from .common import fingerprint
from .contracts import evaluation_revision, initial_identity
from . import contracts


def limits(data, profile, timeout=None):
    settings = profile.get('settings', {})
    names = {key.lower(): key for key in settings}
    if len(names) != len(settings):
        raise ValueError('Duplicate case-insensitive git-ez setting')
    keys = ['agentMaxTurns', 'agentMaxToolCalls']
    if profile.get('check'):
        keys.append('validationAttempts')
    return {'resolution_timeout': timeout or profile.get('timeout') or data.get('timeouts', {}).get('resolution', 300),
            'evaluation_timeout': data.get('timeouts', {}).get('evaluation', 60),
            'resources': {k: data.get('environment', {}).get(k, v) for k, v in {'cpus': 2, 'memory': '1g', 'pids': 256}.items()},
            'agent': {key: settings.get(names.get(key.lower())) for key in keys},
            'check': profile.get('check', [])}


def preflight(root, profile, selected, timeout=None):
    """Resolve and pin every reference before any model call; no hidden assets mounted."""
    from .execution import Docker, DEFAULT_IMAGE, binary_metadata
    from .workspace import prepare, delete_workspace
    images, cases = {}, []
    revision = evaluation_revision(root)
    def image(name, requirements):
        if name not in images:
            docker = Docker(name, requirements)
            observed = docker.inspect()
            docker.image = observed['id']
            with tempfile.TemporaryDirectory(prefix='ez-version-') as temporary:
                version = docker.run(['git', '--version'], Path(temporary))
            if version['exit_code'] or version['timeout']:
                raise RuntimeError('Unable to inspect image Git version')
            images[name] = {k: observed[k] for k in ('id', 'architecture', 'os')} | {'git_version': version['stdout'].strip()}
        return images[name]
    for directory, data, op in selected:
        reference_limits = limits(data, profile, timeout)
        env = data.get('environment', {})
        resolution_image = image(env.get('image', DEFAULT_IMAGE), env)
        evaluation_image = image(env.get('evaluation_image', env.get('image', DEFAULT_IMAGE)), env)
        workspace, _, initial = prepare(root, directory, data, op)
        delete_workspace(root, workspace)
        problem = contracts.problem_digest(initial, op, data)
        tests = fingerprint(Path(directory) / 'evaluation')
        cases.append({'scenario': data['id'], 'name': data['name'], 'difficulty': data['difficulty'],
                      'language': data['language'], 'conflict_expected': data['expectations']['conflict_expected'],
                      'operation': op, 'scenario_fingerprint': fingerprint(directory),
                      'evaluation_fingerprint': tests, 'problem_digest': problem,
                      'functional_digest': contracts.functional_digest(problem, data, tests, evaluation_image, revision),
                      'initial': initial_identity(initial), 'limits': reference_limits,
                      'resolution_image': resolution_image, 'evaluation_image': evaluation_image})
    img = cases[0]['resolution_image']
    executable, binary = binary_metadata(profile['executable'], img['architecture'])
    if any(c['resolution_image']['architecture'] != img['architecture'] for c in cases):
        raise ValueError('Mixed container architectures in corpus')
    with tempfile.TemporaryDirectory(prefix='ez-version-') as temporary:
        response = Docker(img['id']).run(['/opt/git-ez', '--version'], Path(temporary), [(executable, '/opt/git-ez', True)])
    if response['exit_code'] or response['timeout'] or response.get('cleanup_error'):
        raise ValueError('Selected executable --version failed')
    binary['version'] = (response['stdout'].strip() or response['stderr'].strip())
    return {'binary': {k: binary[k] for k in ('version', 'sha256')},
            'execution_contract': contracts.EXECUTION_VERSION,
            'evaluation_revision': revision,
            'evaluation_contract': fingerprint(Path(root) / 'schemas/evaluation.schema.json'),
            'cases': cases}
