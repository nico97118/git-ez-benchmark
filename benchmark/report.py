"""One portable, versioned account of a launch. Raw evidence stays local."""
from collections import Counter
from pathlib import Path

import jsonschema

from . import metrics
from .common import digest, dump, now, read
from .scenarios import behavior

SCHEMA = read(Path(__file__).resolve().parents[1] / 'schemas/report.schema.json')
VALIDATOR = jsonschema.Draft202012Validator(SCHEMA)
BEHAVIORS = ('resolution', 'arbitration', 'clean')


def new_report(name, plan):
    profile = plan.profile
    scenarios = {data['id']: data for _, data, _ in plan.cases}
    rows = []
    for index, slot in enumerate(plan.matrix, 1):
        data = scenarios[slot['scenario']]
        rows.append({**slot, 'id': f'case-{index:05}', 'state': 'pending',
                     'language': data['language'], 'tags': data.get('tags', []),
                     'expected': behavior(data)})
    return {'schema_version': 1, 'id': name, 'created': now(), 'kind': 'run',
            'profile': {key: profile[key] for key in ('name', 'provider', 'model')},
            'settings_digest': digest(profile.get('settings', {})),
            'network': profile.get('network', 'bridge'), 'cases': rows}


def pin(document, context):
    corpus = context['corpus']
    binary = context['binaries'][document['profile']['name']]
    document['binary'] = {key: binary[key] for key in ('version', 'sha256')}
    document['execution_contract'] = corpus['execution_contract']
    document['evaluation_revision'] = corpus['evaluation_revision']
    cases = {(c['scenario'], c['operation']['id']): c for c in corpus['cases']}
    for row in document['cases']:
        case = cases[row['scenario'], row['operation']]
        limits = case['limits'].copy()
        check = limits.pop('check')
        row.update({key: case[key] for key in ('scenario_fingerprint', 'evaluation_fingerprint',
                                                'resolution_image', 'evaluation_image')})
        row.update(initial_digest=digest(case['initial']), limits=limits,
                   check_digest=digest(check) if check else None)


def finish(row, record):
    evaluation = record.get('evaluation') or {}
    resolution = record.get('resolution', {})
    checks = evaluation.get('checks', [])
    observed = record.get('semantic_outcome')
    if not observed:
        observed = 'clean' if record['status'] == 'SUCCESS' else 'undetermined'
    git = [c for c in checks if c['category'] == 'git' and c.get('mandatory', True)]
    inspected = git and all(c['status'] in ('PASS', 'FAIL') for c in git)
    row.update(state='completed', status=record['status'], observed=observed,
               reason=record.get('semantic_outcome') or record['status'],
               integrated=metrics.integration_complete(record) if inspected else None,
               audit=(resolution.get('audit') or {}).get('state', 'missing'),
               checks=[{k: c[k] for k in ('id', 'category', 'status')} for c in checks
                       if c['status'] != 'PASS' and c.get('mandatory', True)],
               metrics=metrics.values(resolution, evaluation))


def summarize(rows):
    completed = [r for r in rows if r['state'] == 'completed']
    counts = Counter(r['status'] for r in completed)
    groups = {}
    for expected in BEHAVIORS:
        group = [r for r in rows if r['expected'] == expected]
        groups[expected] = {'planned': len(group), 'success': sum(r.get('status') == 'SUCCESS' for r in group)}
    return {'planned': len(rows), 'completed': len(completed), 'success': counts['SUCCESS'],
            'behaviors': groups, 'outcomes': dict(counts),
            'issues': dict(Counter(r['reason'] for r in completed if r['status'] != 'SUCCESS'))}


def save(directory, document):
    document['summary'] = summarize(document['cases'])
    dump(directory / 'report.json', document)


def load_report(path):
    document = read(path)
    VALIDATOR.validate(document)
    rows = document['cases']
    if len({r['id'] for r in rows}) != len(rows) or document['summary'] != summarize(rows):
        raise ValueError('Inconsistent report')
    return document
