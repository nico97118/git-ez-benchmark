"""Explicit denominators, failures and matched-pair compatibility."""
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from .common import read

OUTCOMES = ['SUCCESS', 'RESOLUTION_FAILED', 'FUNCTIONAL_FAILURE', 'TIMEOUT', 'PROVIDER_ERROR', 'INFRASTRUCTURE_ERROR', 'EVALUATION_ERROR']


def run_record(path):
    metadata = read(path / 'metadata.json')
    evaluation = None
    if (path / 'latest-evaluation.json').exists():
        latest = read(path / 'latest-evaluation.json')
        evaluation = read(path / 'evaluations' / latest['id'] / 'evaluation.json')
    metadata['evaluation'] = evaluation
    metadata['status'] = evaluation['status'] if evaluation else metadata.get('status', 'INFRASTRUCTURE_ERROR')
    return metadata


def stats(values):
    if not values:
        return None
    return {'n': len(values), 'median': statistics.median(values), 'min': min(values), 'max': max(values),
            'population_stddev': statistics.pstdev(values) if len(values) > 1 else None}


def aggregate(records, planned):
    counts = Counter(r['status'] for r in records)
    evaluable, functional = 0, 0
    for r in records:
        e = r.get('evaluation')
        if not e or e.get('error'):
            continue
        mandatory = [c for c in e['checks'] if c.get('mandatory', True)]
        if any(c['status'] in {'ERROR', 'SKIPPED'} for c in mandatory):
            continue
        if any(c['category'] == 'git' and c['status'] != 'PASS' for c in mandatory):
            continue
        f = [c for c in mandatory if c['category'] in {'functional', 'validity'}]
        if f:
            evaluable += 1
            functional += all(c['status'] == 'PASS' for c in f)
    durations = [r['resolution']['duration'] for r in records if 'resolution' in r]
    metrics = {}
    for name in ['llm_requests', 'conflicts', 'input_tokens', 'output_tokens', 'cost', 'retries']:
        values = [r.get('resolution', {}).get('metrics', {}).get(name) for r in records]
        known = [v for v in values if v is not None]
        metrics[name] = {'available_runs': len(known), 'unavailable_runs': planned - len(known),
                         'total_available': sum(known) if known else None, 'statistics': stats(known)}
    return {'planned': planned, 'completed': len(records), 'missing': planned - len(records),
            'outcomes': {k: counts[k] for k in OUTCOMES},
            'end_to_end_success': {'numerator': counts['SUCCESS'], 'denominator': planned, 'rate': counts['SUCCESS'] / planned if planned else None},
            'functional_success_among_evaluable': {'numerator': functional, 'denominator': evaluable, 'rate': functional / evaluable if evaluable else None},
            'resolution_seconds': stats(durations), 'metrics': metrics,
            'interpretation': 'Descriptive observations; small samples are not statistically conclusive.'}


def report(root, path, group=None):
    path = Path(path)
    if (path / 'metadata.json').exists():
        record = run_record(path)
        return {'id': path.name, 'summary': aggregate([record], 1), 'run': record}
    campaign = read(path / 'campaign.json')
    records = [run_record(Path(root) / 'results' / r['id']) for r in campaign['runs'] if (Path(root) / 'results' / r['id'] / 'metadata.json').exists()]
    result = {'id': path.name, 'summary': aggregate(records, len(campaign['matrix']))}
    if group:
        def key(r):
            return {'model': r['profile']['model'], 'provider': r['profile']['provider'],
                    'version': r['executable'].get('version', 'unavailable'), 'scenario': r['scenario']['id'],
                    'difficulty': r['scenario']['difficulty'], 'operation': r['operation']['type']}[group]
        groups = defaultdict(list)
        planned = Counter()
        by_id = {r['id']: r for r in records}
        for row in campaign['matrix']:
            profile = campaign['profiles'][row['profile']]
            if group in {'model', 'provider'}:
                planned[profile[group]] += 1
            elif group == 'scenario':
                planned[row['scenario']] += 1
            else:
                # Count missing runs from the immutable matrix metadata.
                planned[str(row.get(group, 'unavailable'))] += 1
        for r in records:
            groups[str(key(r))].append(r)
        if group in {'difficulty', 'operation', 'version'}:
            planned = Counter()
            for i, row in enumerate(campaign['matrix']):
                reference = next((by_id.get(x['id']) for x in campaign['runs'] if x['matrix_index'] == i), None)
                value = key(reference) if reference else row.get('operation_type' if group == 'operation' else group, 'unavailable')
                planned[str(value)] += 1
        result['groups'] = {k: aggregate(groups[k], planned[k]) for k in planned}
    return result


def compatibility(left, right):
    differences = []
    for key in ['scenario_fingerprint', 'evaluation_fingerprint', 'benchmark_fingerprint', 'initial', 'operation', 'environment']:
        a = left.get('evaluation', {}).get(key) if key == 'evaluation_fingerprint' and left.get('evaluation') else left.get(key)
        b = right.get('evaluation', {}).get(key) if key == 'evaluation_fingerprint' and right.get('evaluation') else right.get(key)
        if a != b:
            differences.append(key)
    if left.get('resolution', {}).get('timeout_seconds') != right.get('resolution', {}).get('timeout_seconds'):
        differences.append('resolution.timeout_seconds')
    for key in ['evaluator_fingerprint', 'contract_fingerprint']:
        if (left.get('evaluation') or {}).get(key) != (right.get('evaluation') or {}).get(key):
            differences.append(key)
    for key in ['settings', 'check', 'timeout', 'network']:
        if left['profile'].get(key) != right['profile'].get(key):
            differences.append('profile.' + key)
    return differences


def compare(root, left_path, right_path):
    def records(path):
        c = read(Path(path) / 'campaign.json')
        groups = defaultdict(list)
        for row in c['matrix']:
            groups[(row['scenario'], row['operation'])]  # Preserve planned-but-missing pairs.
        for r in c['runs']:
            path = Path(root) / 'results' / r['id']
            if (path / 'metadata.json').exists():
                record = run_record(path)
                groups[(record['scenario']['id'], record['operation']['id'])].append(record)
        return c, groups
    lc, left = records(left_path)
    rc, right = records(right_path)
    pairs = []
    for pair in sorted(set(left) | set(right)):
        a, b = left.get(pair, []), right.get(pair, [])
        differences = sorted({d for x in a for y in b for d in compatibility(x, y)})
        if not a or not b:
            differences.append('missing executions on one or both sides')
        lp = sum((r['scenario'], r['operation']) == pair for r in lc['matrix'])
        rp = sum((r['scenario'], r['operation']) == pair for r in rc['matrix'])
        if len(a) != lp or len(b) != rp:
            differences.append('incomplete execution matrix')
        pairs.append({'scenario': pair[0], 'operation': pair[1], 'compatible': not differences,
                      'differences': differences, 'left': aggregate(a, lp), 'right': aggregate(b, rp)})
    return {'left': Path(left_path).name, 'right': Path(right_path).name, 'matched_pairs': pairs,
            'compatible': all(p['compatible'] for p in pairs),
            'note': 'Compare compatible matched pairs; model/provider/executable differences are intended comparison axes.'}


def terminal(document):
    if 'summary' not in document:
        return str(document)
    s = document['summary']
    lines = [f"{document['id']}: {s['completed']}/{s['planned']} completed ({s['missing']} missing)"]
    lines.extend(f'  {k}: {v}' for k, v in s['outcomes'].items())
    for label, name in [('End-to-end success', 'end_to_end_success'), ('Functional success among evaluable', 'functional_success_among_evaluable')]:
        rate = s[name]
        lines.append(f"  {label}: {rate['numerator']}/{rate['denominator']}")
    lines.append(s['interpretation'])
    if document.get('groups'):
        for key, summary in document['groups'].items():
            rate = summary['end_to_end_success']
            lines.append(f"  {key}: {rate['numerator']}/{rate['denominator']} end-to-end successes")
    return '\n'.join(lines)
