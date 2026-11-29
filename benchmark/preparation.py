"""Resolve experiment references before execution, independently of result storage."""
import tempfile
from pathlib import Path
from .common import fingerprint
from .contracts import evaluation_revision, initial_identity
from . import contracts
from .storage import limits, register


def preflight(root, profiles, timeout=None, *, selected=None):
    """Resolve and pin every reference before any model call; no hidden assets mounted."""
    from .scenarios import discover
    from .execution import Docker, DEFAULT_IMAGE, binary_metadata
    from .workspace import prepare, delete_workspace
    inventory = [(selected[0], selected[1])] if selected else discover(root)
    if not inventory:
        raise ValueError('Empty corpus')
    first = next(iter(profiles.values()))
    images, cases = {}, []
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
    for directory, data in inventory:
        reference_limits = limits(data, first, timeout)
        if any(limits(data, profile, timeout) != reference_limits for profile in profiles.values()):
            raise ValueError('Profiles must share resolution limits and visible checks')
        env = data.get('environment', {})
        resolution_image = image(env.get('image', DEFAULT_IMAGE), env)
        evaluation_image = image(env.get('evaluation_image', env.get('image', DEFAULT_IMAGE)), env)
        for op in ([selected[2]] if selected else data['operations']):
            workspace, _, initial = prepare(root, directory, data, op)
            delete_workspace(root, workspace)
            cases.append({'scenario': data['id'], 'name': data['name'], 'difficulty': data['difficulty'],
                          'language': data['language'], 'conflict_expected': data['expectations']['conflict_expected'],
                          'operation': op, 'scenario_fingerprint': fingerprint(directory),
                          'evaluation_fingerprint': fingerprint(Path(directory) / 'evaluation'),
                          'initial': initial_identity(initial), 'limits': reference_limits,
                          'resolution_image': resolution_image, 'evaluation_image': evaluation_image})
    binaries = {}
    for name, profile in profiles.items():
        img = cases[0]['resolution_image']
        executable, binary = binary_metadata(profile['executable'], img['architecture'])
        if any(c['resolution_image']['architecture'] != img['architecture'] for c in cases):
            raise ValueError('Mixed container architectures in corpus')
        with tempfile.TemporaryDirectory(prefix='ez-version-') as temporary:
            response = Docker(img['id']).run(['/opt/git-ez', '--version'], Path(temporary), [(executable, '/opt/git-ez', True)])
        if response['exit_code'] or response['timeout'] or response.get('cleanup_error'):
            raise ValueError('Selected executable --version failed')
        binary['version'] = (response['stdout'].strip() or response['stderr'].strip())
        binaries[name] = binary
    identities = {(b['version'], b['sha256']) for b in binaries.values()}
    if len(identities) != 1:
        raise ValueError('One campaign must use a single git-ez version and binary; launch versions separately')
    corpus = {'schema_version': 2, 'execution_contract': contracts.EXECUTION_VERSION,
              'scope': 'individual' if selected else 'full', 'evaluation_revision': evaluation_revision(root),
              'evaluation_contract': fingerprint(Path(root) / 'schemas/evaluation.schema.json'), 'cases': cases}
    group = register(root, corpus, next(iter(binaries.values())))
    return {'group': group, 'corpus': corpus, 'binaries': binaries}


