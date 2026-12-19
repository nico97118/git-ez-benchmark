"""One portable, versioned account of a launch. Raw evidence stays local."""
from collections import Counter
from pathlib import Path

import jsonschema

from . import metrics
from .audit import PROVENANCE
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
    return {'schema_version': 2, 'id': name, 'created': now(), 'kind': 'run',
            'profile': {key: profile[key] for key in ('name', 'provider', 'model')},
            'profile_digest': digest({k: v for k, v in profile.items() if k != 'executable'}),
            'timeout_override': plan.definition.get('execution', {}).get('timeout'),
            'selection_digest': digest(plan.matrix),
            'settings_digest': digest(profile.get('settings', {})),
            'endpoint_digest': digest(profile.get('endpoint')), 'audit_contract': PROVENANCE['sha256'],
            'network': profile.get('network', 'bridge'), 'cases': rows}


def pin(document, context):
    for key in ('binary', 'execution_contract', 'evaluation_revision'):
        document[key] = context[key]
    cases = {(c['scenario'], c['operation']['id']): c for c in context['cases']}
    for row in document['cases']:
        case = cases[row['scenario'], row['operation']]
        limits = case['limits'].copy()
        check = limits.pop('check')
        row.update({key: case[key] for key in ('scenario_fingerprint', 'evaluation_fingerprint',
                                                'problem_digest', 'functional_digest',
                                                'resolution_image', 'evaluation_image')})
        row.update(initial_digest=digest(case['initial']), limits=limits,
                   check_digest=digest(check) if check else None)


def finish(row, record):
    evaluation = record.get('evaluation') or {}
    resolution = record.get('resolution', {})
    checks = evaluation.get('checks', [])
    observed = record.get('semantic_outcome')
    if not observed:
        if record['status'] == 'SUCCESS':
            observed = 'clean'
        elif resolution.get('exit_code') == 0 and metrics.integration_complete(record):
            observed = 'integrated'
        else:
            observed = 'undetermined'
    git = [c for c in checks if c['category'] == 'git' and c.get('mandatory', True)]
    inspected = git and all(c['status'] in ('PASS', 'FAIL') for c in git)
    functional = [c for c in checks if c['category'] in ('functional', 'validity') and c.get('mandatory', True)]
    evaluable = (functional and record['status'] != 'INFRASTRUCTURE_ERROR' and not evaluation.get('error')
                 and all(c['status'] == 'PASS' for c in git)
                 and all(c['status'] in ('PASS', 'FAIL') for c in functional))
    origin = None
    if record['status'] == 'RESOLUTION_FAILED' and resolution.get('exit_code'):
        origin = metrics.failure_origin(resolution, row.get('limits'))
    row.update(state='completed', status=record['status'], observed=observed,
               reason=record.get('semantic_outcome') or origin or record['status'],
               functional=all(c['status'] == 'PASS' for c in functional) if evaluable else None,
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
    functional = [r['functional'] for r in completed if r.get('functional') is not None]
    return {'functional': {'success': sum(functional), 'evaluable': len(functional)},
            'usage': metrics.aggregate(rows),
            'planned': len(rows), 'completed': len(completed), 'success': counts['SUCCESS'],
            'behaviors': groups, 'outcomes': dict(counts),
            'issues': dict(Counter(r['reason'] for r in completed if r['status'] != 'SUCCESS'))}


def save(directory, document):
    document['summary'] = summarize(document['cases'])
    dump(directory / 'report.json', document)


def load_report(path):
    document = read(path)
    if isinstance(document, dict) and document.get('schema_version') != 2:
        raise ValueError(f'{path}: expected report schema 2 with functional identity')
    VALIDATOR.validate(document)
    rows = document['cases']
    slots = {(r['scenario'], r['operation'], r['repetition']) for r in rows}
    if (len(slots) != len(rows) or len({r['id'] for r in rows}) != len(rows)
            or any(r['profile'] != document['profile']['name'] for r in rows)
            or document['summary'] != summarize(rows)):
        raise ValueError('Inconsistent report')
    return document
