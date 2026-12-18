"""Metric semantics and complete-only populations shared by reports/comparisons."""
from collections import Counter
import statistics
from .audit import TOKENS, STATES, consistency

COUNTERS = {
    'conflicts': ('encountered', 'files', 'resolved_by_llm', 'unresolved'),
    'resolution': ('attempts', 'initial_attempts', 'automatic_retries', 'user_requested_revisions',
                   'validation_driven_revisions', 'accepted_proposals', 'rejected_proposals', 'invalid_proposals'),
    'validation': ('executions', 'passed', 'failed', 'interrupted', 'timed_out'),
    'decision_validation': ('executions', 'passed', 'failed', 'interrupted', 'timed_out'),
    'llm': ('generation_calls', 'model_calls', 'failed_model_calls'),
}
RATIOS = {'attempts_per_observed_conflict': ('resolution.attempts', 'conflicts.encountered'),
          'model_invocations_per_observed_conflict': ('llm.model_calls', 'conflicts.encountered'),
          'model_invocations_per_attempt': ('llm.model_calls', 'resolution.attempts')}
NAMES = [f'{group}.{key}' for group, keys in COUNTERS.items() for key in keys] + [
    'conflicts.resolved_by_rerere', 'conflicts.resolved_by_other', 'llm.successful_model_calls',
    'http_requests', 'provider_retries', 'git_ez_seconds', 'model_seconds', 'wall_seconds',
    'evaluation_seconds', 'cost'] + list(TOKENS) + list(RATIOS)


def stats(values):
    if not values:
        return None
    return {'n': len(values), 'median': statistics.median(values), 'mean': statistics.mean(values),
            'min': min(values), 'max': max(values),
            'population_stddev': statistics.pstdev(values) if len(values) > 1 else None}


def metric(status='unavailable', value=None, **extra):
    return {'status': status, 'value': value, **extra}


def failure_origin(resolution):
    if resolution.get('exit_code') == 0:
        return None
    audit = resolution.get('audit') or {}
    if audit.get('state') == 'valid' and not consistency(audit, resolution) and not audit.get('consistency_diagnostics'):
        outcome = audit['summary']['outcome']
        failure = outcome['failure']
        if (failure and outcome['status'] == 'arbitration_required'
                and failure['category'] == 'arbitration' and outcome['exit_code'] == 1
                and not outcome['integration_completed']):
            return 'arbitration'
        if failure and outcome['status'] in {'failed', 'interrupted'}:
            category = failure['category']
            if category in {'provider', 'resolution', 'git', 'configuration', 'validation', 'interruption', 'internal', 'unknown'}:
                return category
    return 'unknown'


def values(resolution, evaluation=None):
    result = {name: metric() for name in NAMES}
    if resolution.get('duration') is not None:
        result['wall_seconds'] = metric('complete', resolution['duration'])
    if evaluation and evaluation.get('execution', {}).get('duration') is not None:
        result['evaluation_seconds'] = metric('complete', evaluation['execution']['duration'])
    audit = resolution.get('audit') or {}
    if audit.get('state') != 'valid':
        return result
    summary = audit['summary']
    for group, keys in COUNTERS.items():
        for key in keys:
            result[group + '.' + key] = metric('complete', summary[group][key])
    for field in ('resolved_by_rerere', 'resolved_by_other'):
        result['conflicts.' + field] = summary['conflicts'][field].copy()
    for field in TOKENS:
        result[field] = summary['llm']['usage'].get(field, metric()).copy()
    result['llm.successful_model_calls'] = metric('complete', summary['llm']['model_calls'] - summary['llm']['failed_model_calls'])
    result['git_ez_seconds'] = metric('complete', summary['timing']['duration_ms'] / 1000)
    result['model_seconds'] = metric('complete', summary['llm']['duration_ms'] / 1000)
    for name, (numerator, denominator) in RATIOS.items():
        a, b = result[numerator], result[denominator]
        if a['status'] == b['status'] == 'complete':
            result[name] = metric('complete', a['value'] / b['value']) if b['value'] else metric('not_applicable')
    return result


def legacy_metrics(resolution):
    v = values(resolution)
    def complete(name):
        return v[name]['value'] if v[name]['status'] == 'complete' else None
    # Do not change the meaning of old ambiguous request/retry slots.
    return {'llm_requests': None, 'conflicts': complete('conflicts.encountered'),
            'input_tokens': complete('input_tokens'), 'output_tokens': complete('output_tokens'),
            'cost': None, 'retries': None}


def integration_complete(record):
    e = record.get('evaluation') or {}
    if e.get('arbitration_expected'):
        final = e.get('git_state') or {}
        return bool(final) and not final['unfinished'] and not final['unmerged']
    checks = [c for c in e.get('checks', []) if c['category'] == 'git' and c.get('mandatory', True)]
    return bool(checks) and all(c['status'] == 'PASS' for c in checks)


def aggregate(records, planned):
    audits = [r.get('resolution', {}).get('audit') or {} for r in records]
    states = Counter(a.get('state', 'missing') for a in audits)
    contracts = [a.get('provenance') for a in audits if a.get('state') == 'valid']
    contract = contracts[0] if contracts and all(c == contracts[0] for c in contracts) else None
    states['missing'] += planned - len(records)
    observations = [(r, values(r.get('resolution', {}), r.get('evaluation'))) for r in records]
    aggregates = {}
    for name in NAMES:
        coverage = Counter()
        complete, partial, successful, failed = [], [], [], []
        for record, metrics in observations:
            value = metrics[name]
            coverage[value['status']] += 1
            if value['status'] == 'complete':
                complete.append(value['value'])
                (successful if record['status'] == 'SUCCESS' else failed).append(value['value'])
            elif value['status'] == 'partial':
                partial.append(value['value'])
        coverage['unavailable'] += planned - len(records)
        aggregates[name] = {
            'population': 'complete observations only; partial values are separate subtotals',
            'coverage': {s: coverage[s] for s in ['complete', 'partial', 'unavailable', 'not_applicable']},
            'denominator': planned, 'known_zero': complete.count(0),
            'complete': {'statistics': stats(complete), 'sum': sum(complete) if complete else None},
            'partial_subtotals': {'statistics': stats(partial), 'sum': sum(partial) if partial else None},
            'successful_complete': {'statistics': stats(successful), 'sum': sum(successful) if successful else None},
            'failed_complete': {'statistics': stats(failed), 'sum': sum(failed) if failed else None},
        }
    origins = Counter(failure_origin(r.get('resolution', {'exit_code': 125})) for r in records)
    completed = sum(integration_complete(r) for r in records)
    inspected = sum(bool(checks := [c for c in (r.get('evaluation') or {}).get('checks', []) if c['category'] == 'git' and c.get('mandatory', True)])
                    and all(c['status'] in {'PASS', 'FAIL'} for c in checks) for r in records)
    return {'contract': contract, 'states': {s: states[s] for s in STATES}, 'metrics': aggregates,
            'failure_categories': {k: origins[k] for k in ['provider', 'resolution', 'git', 'configuration', 'validation', 'interruption', 'internal', 'unknown']},
            'integration_completion': {'numerator': completed, 'denominator': planned,
                                       'rate': completed / planned if planned else None, 'inspected': inspected,
                                       'unknown': planned - inspected, 'failed_checks': inspected - completed}}


def paired(left, right, planned_pairs):
    """Repetition pairs, never Cartesian products or complete-vs-partial totals."""
    output = {}
    compatible_pairs = []
    for a, b in zip(left, right):
        aa = a.get('resolution', {}).get('audit') or {}
        bb = b.get('resolution', {}).get('audit') or {}
        compatible = aa.get('state') == bb.get('state') == 'valid' and aa.get('provenance') == bb.get('provenance') and not aa.get('consistency_diagnostics') and not bb.get('consistency_diagnostics')
        if compatible:
            compatible = aa['summary']['operation']['type'] == bb['summary']['operation']['type']
        compatible_pairs.append((a, b, compatible))
    for name in NAMES:
        av, bv = [], []
        for a, b, compatible in compatible_pairs:
            if not compatible and name not in {'wall_seconds', 'evaluation_seconds'}:
                continue
            x, y = values(a.get('resolution', {}), a.get('evaluation'))[name], values(b.get('resolution', {}), b.get('evaluation'))[name]
            if x['status'] == y['status'] == 'complete':
                av.append(x['value'])
                bv.append(y['value'])
        output[name] = {'complete_pairs': len(av), 'planned_pairs': planned_pairs,
                        'left': stats(av), 'right': stats(bv), 'right_minus_left': stats([b-a for a, b in zip(av, bv)])}
    return {'semantic_compatible_pairs': sum(c for _, _, c in compatible_pairs), 'metrics': output}
