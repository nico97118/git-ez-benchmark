"""Shared comparison policy: common experiment conditions, separate model settings."""
from collections import defaultdict
from .common import read
from .storage import configuration, digest, group_of, limits, locate, safe_path, validate
from .contracts import initial_identity


def conditions(record, corpus=None):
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
        'limits': limits(record.get('scenario', {}), profile, record.get('resolution', {}).get('timeout_seconds'), corpus=corpus),
    })
    if environment.get('limits') is not None:
        values['limits']['resources'] = environment['limits']
    return values


def compatibility(left, right, corpus=None):
    a, b = conditions(left, corpus), conditions(right, corpus)
    return [key for key in a if a[key] != b[key]]


def reference_errors(record, case, identity, config, corpus):
    actual = conditions(record, corpus)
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
    if configuration(record['profile'], corpus) != {k: config[k] for k in ('provider', 'model', 'endpoint', 'network', 'settings')}:
        errors.append('configuration differs from campaign')
    resources = record.get('environment', {}).get('limits')
    if resources is not None and resources != case['limits']['resources']:
        errors.append('observed resource limits differ from corpus')
    return errors


def load_group(root, value):
    path = locate(root, value)
    group = group_of(path)
    if group is None:
        raise ValueError('Select a corpus/git-ez group (legacy results must be migrated first)')
    group = safe_path(root, group)
    identity = read(group / 'group.json')
    corpus = read(group.parent / 'corpus.json')
    validate(root, 'group', identity)
    validate(root, 'corpus', corpus)
    payload = {k: v for k, v in corpus.items() if k != 'id'}
    if digest(payload) != corpus['id'] or identity['corpus_id'] != corpus['id'] or identity['id'] != group.name:
        raise ValueError('Group or corpus manifest has been modified')
    return group, identity, corpus


def validate_matrix(campaign, cases):
    seen = set()
    profiles = set(campaign['profiles'])
    counts = defaultdict(int)
    for row in campaign['matrix']:
        key = (row['scenario'], row['operation'])
        if key not in cases or row['profile'] not in profiles:
            raise ValueError('Campaign matrix references an unknown case/profile')
        repetition = row['repetition']
        if not isinstance(repetition, int) or isinstance(repetition, bool) or repetition < 1:
            raise ValueError('Invalid repetition slot')
        slot = (*key, row['profile'], repetition)
        if slot in seen:
            raise ValueError('Duplicate planned execution slot')
        seen.add(slot); counts[(*key, row['profile'])] += 1
        for field in ('scenario_fingerprint', 'evaluation_fingerprint'):
            if field in row and row[field] != cases[key][field]:
                raise ValueError('Campaign matrix references a different corpus revision')
    repetitions = campaign['definition'].get('repetitions', 1)
    complete = all(counts[(*key, name)] == repetitions for key in cases for name in profiles)
    if campaign.get('comparative') and not complete:
        raise ValueError('Comparative campaign does not plan the complete corpus for each profile')
    return complete and campaign.get('comparative', False)
