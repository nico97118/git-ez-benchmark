"""Shared comparison policy: common experiment conditions, separate model settings."""
from .storage import configuration, limits
from .contracts import initial_identity


def conditions(record):
    evaluation = record.get('evaluation') or {}
    environment = record.get('environment') or {}
    profile = record.get('profile') or {}
    values = {key: record.get(key) for key in ('scenario_fingerprint', 'initial', 'operation')}
    values['initial'] = initial_identity(values['initial']) if values['initial'] is not None else None
    values.update({
        'evaluation_fingerprint': evaluation.get('evaluation_fingerprint', record.get('evaluation_fingerprint')),
        'evaluation_revision': evaluation.get('evaluator_fingerprint', record.get('evaluation_revision')),
        'evaluation_contract': evaluation.get('contract_fingerprint'),
        'executable': {k: record.get('executable', {}).get(k) for k in ('version', 'sha256')},
        'resolution_image': {k: environment.get(k) for k in ('id', 'architecture', 'os')},
        'evaluation_image': evaluation.get('environment', {}).get('id'),
        'limits': limits(record.get('scenario', {}), profile, record.get('resolution', {}).get('timeout_seconds')),
    })
    if environment.get('limits') is not None:
        values['limits']['resources'] = environment['limits']
    return values


def compatibility(left, right):
    a, b = conditions(left), conditions(right)
    return [key for key in a if a[key] != b[key]]


def reference_errors(record, case, identity, config, corpus):
    actual = conditions(record)
    expected = {key: case[key] for key in ('scenario_fingerprint', 'evaluation_fingerprint', 'initial', 'operation', 'limits')}
    expected['initial'] = initial_identity(expected['initial'])
    expected.update({
        'executable': identity['executable'],
        'evaluation_revision': corpus['evaluation_revision'],
        'evaluation_contract': corpus['evaluation_contract'],
        'resolution_image': {k: case['resolution_image'][k] for k in ('id', 'architecture', 'os')},
        'evaluation_image': case['evaluation_image']['id'],
    })
    # Failed preflight/execution can legitimately leave these observations unavailable.
    unavailable = set()
    if not record.get('executable'):
        unavailable.add('executable')
    if not record.get('environment'):
        unavailable.add('resolution_image')
    if not record.get('resolution'):
        unavailable.add('limits')
    if not record.get('evaluation'):
        unavailable.update(('evaluation_revision', 'evaluation_contract', 'evaluation_image'))
    errors = [key + ' differs from corpus' for key in expected if key not in unavailable and actual[key] != expected[key]]
    if configuration(record['profile']) != {k: config[k] for k in ('provider', 'model', 'endpoint', 'network', 'settings')}:
        errors.append('configuration differs from campaign')
    resources = record.get('environment', {}).get('limits')
    if resources is not None and resources != case['limits']['resources']:
        errors.append('observed resource limits differ from corpus')
    return errors
