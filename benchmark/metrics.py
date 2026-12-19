"""Metric semantics and complete-only populations for individual reports."""
from collections import Counter
import statistics
from .audit import TOKENS, consistency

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


def _likely_turn_limit(summary, limits):
    # The summary counts the rejected request. The turn limit applies per
    # attempt, while audit counters cover the whole operation.
    turns = (limits or {}).get('agent', {}).get('agentMaxTurns')
    llm = summary['llm']
    return (type(turns) is int and turns > 0
            and summary['resolution']['attempts'] == llm['generation_calls'] == 1
            and llm['model_calls'] == turns + 1 and llm['failed_model_calls'] == 1)


def failure_origin(resolution, limits=None):
    if resolution.get('exit_code') == 0:
        return None
    audit = resolution.get('audit') or {}
    if audit.get('state') != 'valid' or consistency(audit, resolution) or audit.get('consistency_diagnostics'):
        return 'unknown'
    summary = audit['summary']
    outcome = summary['outcome']
    failure = outcome['failure']
    if not failure:
        return 'unknown'
    category = failure['category']
    if (outcome['status'] == 'arbitration_required' and category == 'arbitration'
            and outcome['exit_code'] == 1 and not outcome['integration_completed']):
        return 'arbitration'
    if outcome['status'] == 'failed' and not outcome['integration_completed']:
        if category == 'budget':
            return 'budget_exhausted'
        if category == failure['code'] == 'unknown' and _likely_turn_limit(summary, limits):
            return 'probable_model_budget_exhaustion'
    if outcome['status'] in {'failed', 'interrupted'} and category in {
            'provider', 'resolution', 'git', 'configuration', 'validation', 'interruption', 'internal'}:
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


def integration_complete(record):
    e = record.get('evaluation') or {}
    if e.get('arbitration_expected'):
        final = e.get('git_state') or {}
        return bool(final) and not final['unfinished'] and not final['unmerged']
    checks = [c for c in e.get('checks', []) if c['category'] == 'git' and c.get('mandatory', True)]
    return bool(checks) and all(c['status'] == 'PASS' for c in checks)


def aggregate(rows):
    """Keep unknown observations and partial subtotals out of complete populations."""
    result = {}
    for key in ('input_tokens', 'output_tokens', 'llm.model_calls', 'resolution.attempts',
                'wall_seconds', 'evaluation_seconds'):
        samples = [row.get('metrics', {}).get(key, metric()) for row in rows]
        complete = [m['value'] for m in samples if m['status'] == 'complete']
        partial = [m['value'] for m in samples if m['status'] == 'partial']
        result[key] = {'coverage': dict(Counter(m['status'] for m in samples)),
                       'complete': stats(complete),
                       'sum': sum(complete) if complete else None,
                       'partial_subtotal': sum(partial) if partial else None}
    return result
