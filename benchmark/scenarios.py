"""Versioned declarative definitions and discovery."""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
import jsonschema
import yaml
from .common import inside


def load(root, path, kind):
    data = yaml.safe_load(Path(path).read_text())
    schema = json.loads((Path(root) / 'schemas' / f'{kind}.schema.json').read_text())
    jsonschema.Draft202012Validator(schema).validate(data)
    return data


def discover(root, *, manifests=None):
    result = []
    for manifest in sorted(manifests if manifests is not None else (Path(root) / 'scenarios').glob('*/scenario.yaml')):
        data = load(root, manifest, 'scenario')
        if data['id'] != manifest.parent.name:
            raise ValueError(f'Scenario ID must match directory: {manifest}')
        ids = [op['id'] for op in data['operations']]
        if len(ids) != len(set(ids)):
            raise ValueError('Duplicate operation ID')
        if data['expectations'].get('arbitration_required'):
            if not data['expectations']['conflict_expected'] or any(op['type'] != 'merge' for op in data['operations']):
                raise ValueError('Arbitration scenarios require an expected merge conflict')
        repo = data['repository']
        required = 'setup' if repo['type'] == 'generated' else 'bundle'
        for relative in [repo.get(required, ''), data['evaluation']['entrypoint'], *([data['evaluation']['reference']] if data['evaluation'].get('reference') else [])]:
            if not relative or not inside(manifest.parent, relative).is_file():
                raise ValueError(f'Missing scenario file: {relative}')
        for control in data['evaluation']['negative_controls']:
            if isinstance(control, dict) and not inside(manifest.parent, control['script']).is_file():
                raise ValueError('Missing negative-control script')
        for op in data['operations']:
            if op['checkout'] == op['target']:
                raise ValueError('Checkout and target branches must differ')
            for ref in [op['checkout'], op['target']]:
                if ref.startswith('-') or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_./-]*', ref) or '..' in ref:
                    raise ValueError(f'Unsafe branch name: {ref}')
        result.append((manifest.parent, data))
    return result


def scenario(root, name):
    paths = [p for p in (Path(root) / 'scenarios').glob('*/scenario.yaml')
             if p.parent.name == name or p.parent.name.split('-')[0] == name]
    if len(paths) != 1:
        raise ValueError(f'Unknown or ambiguous scenario: {name}')
    return discover(root, manifests=paths)[0]


def operation(data, name):
    matches = [op for op in data['operations'] if op['id'] == name]
    if len(matches) != 1:
        raise ValueError(f'Unsupported operation {name} for {data["id"]}')
    return matches[0]


def profiles(root, path=None):
    file = Path(path) if path else Path(root) / 'profiles.local.yaml'
    data = yaml.safe_load(file.read_text())
    if not isinstance(data, dict) or set(data) != {'profiles'}:
        raise ValueError('Profile file must contain only profiles')
    result = {}
    for entry in data['profiles']:
        schema = json.loads((Path(root) / 'schemas/profile.schema.json').read_text())
        jsonschema.validate(entry, schema)
        if entry['name'] in result:
            raise ValueError('Duplicate profile')
        if entry.get('network', '').startswith('container:'):
            raise ValueError('Shared-container networking is not supported')
        credential = entry.get('credential_env', '')
        if credential in {'PATH', 'HOME', 'ENV', 'BASH_ENV'} or credential.startswith(('GIT_', 'DOCKER_', 'LD_', 'PYTHON')):
            raise ValueError('Credential environment name conflicts with runtime controls')
        settings = entry.get('settings', {})
        # Only native git-ez configuration, never arbitrary Git settings or credentials.
        def no_credentials(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if re.search(r'(?i)(api.?key|token$|password|secret|authorization)', key) and key not in {'max_tokens', 'max_completion_tokens'}:
                        raise ValueError('Credentials must be supplied through credential_env')
                    no_credentials(item)
            elif isinstance(value, list):
                for item in value:
                    no_credentials(item)
        no_credentials(settings)
        for key in settings:
            if not re.fullmatch('[A-Za-z][A-Za-z0-9]*', key) or key.lower() in {'apikey', 'apikeyenv', 'provider', 'model', 'endpoint', 'cabundle'}:
                raise ValueError(f'Unsupported profile setting: {key}')
        if entry.get('endpoint'):
            url = urlsplit(entry['endpoint'])
            if url.scheme not in {'http', 'https'} or url.username or url.password or url.query or url.fragment:
                raise ValueError('Endpoint must be HTTP(S), without credentials, query or fragment')
        result[entry['name']] = entry
    return result
