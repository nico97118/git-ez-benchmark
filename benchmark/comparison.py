"""Descriptive comparisons. Each operation has one vote, regardless of repetitions."""
from collections import Counter, defaultdict
from fractions import Fraction
from statistics import mean, median

from .compatibility import scope
from .metrics import metric

MEASURES = ('wall_seconds', 'git_ez_seconds', 'model_seconds', 'evaluation_seconds',
            'llm.model_calls', 'llm.generation_calls', 'resolution.attempts',
            'input_tokens', 'output_tokens', 'total_tokens', 'cost')


def distribution(values):
    if not values:
        return None
    ordered = sorted(values)
    return dict(n=len(values), mean=mean(values), median=median(values),
                p95=ordered[(95 * len(values) - 1) // 100])


def usage(rows, key):
    samples = [(row['status'], row['metrics'].get(key, metric())) for row in rows]
    complete = [m['value'] for _, m in samples if m['status'] == 'complete']
    partial = [m['value'] for _, m in samples if m['status'] == 'partial']
    successes = [m['value'] for status, m in samples if status == 'SUCCESS' and m['status'] == 'complete']
    return dict(total=sum(complete) if complete else None, n=len(complete),
                partial=sum(partial) if partial else None, partial_n=len(partial),
                successful=distribution(successes))


def observations(rows):
    done = [r for r in rows if r['state'] == 'completed']
    failures = defaultdict(Counter)
    verdicts = Counter()
    for row in done:
        verdicts[row['reason']] += 1
        if row['status'] != 'SUCCESS':
            # Report rows retain mandatory non-passing checks, including skipped ones.
            failures[row['reason']].update({
                f"{c['category']} / {c['id']} / {c['status']}" for c in row['checks']
            })
    return dict(planned=len(rows), completed=len(done),
                success=sum(r['status'] == 'SUCCESS' for r in done),
                verdicts=dict(verdicts), diagnostics=dict(failures),
                usage={k: usage(done, k) for k in MEASURES}, repetitions=rows)


def proportions(counts, n):
    return {key: Fraction(count, n) for key, count in counts.items()}


def divergences(samples):
    if len({Fraction(s['success'], s['completed']) for s in samples}) > 1:
        yield 'result'
    verdicts = [proportions(s['verdicts'], s['completed']) for s in samples]
    if any(v != verdicts[0] for v in verdicts):
        yield 'behavior'
    for reason in set().union(*(s['diagnostics'] for s in samples)):
        checks = [proportions(s['diagnostics'][reason], s['verdicts'][reason])
                  for s in samples if reason in s['diagnostics']]
        if any(c != checks[0] for c in checks):
            yield 'diagnostic'
            break


def analyze(operation):
    samples = [observations(rows) for rows in operation.pop('groups')]
    successes = sum(s['success'] > 0 for s in samples)
    flags = list(divergences(samples))
    if not successes:
        flags.append('common failure')
    if successes == 1:
        flags.append('exclusive success')
    technical = {'TIMEOUT', 'INFRASTRUCTURE_ERROR', 'PROVIDER_ERROR', 'EVALUATION_ERROR'}
    if any(r.get('status') in technical for s in samples for r in s['repetitions']):
        flags.append('technical incident')
    operation.update(samples=samples, flags=flags, divergent=any(
        f in flags for f in ('result', 'behavior', 'diagnostic')),
        common_success=successes == len(samples),
        comparable=[k for k in MEASURES if all(s['usage'][k]['successful'] for s in samples)])


def rates(samples):
    return dict(operations=len(samples), planned=sum(s['planned'] for s in samples),
                completed=sum(s['completed'] for s in samples), success=sum(s['success'] for s in samples),
                rate=mean(s['success'] / s['completed'] for s in samples))


def summary(operations, index):
    samples = [op['samples'][index] for op in operations]
    behaviors = defaultdict(list)
    for op, sample in zip(operations, samples):
        behaviors[op['expected']].append(sample)
    measures = {}
    for key in MEASURES:
        usage_rows = [s['usage'][key] for s in samples]
        eligible = [u['successful'] for u, op in zip(usage_rows, operations) if key in op['comparable']]
        totals = {field: sum(u[field] for u in usage_rows if u[field] is not None)
                  for field in ('total', 'n', 'partial', 'partial_n')}
        if not totals['n']:
            totals['total'] = None
        if not totals['partial_n']:
            totals['partial'] = None
        measures[key] = dict(**totals, efficiency=distribution([m['mean'] for m in eligible]),
                             measured_successes=sum(m['n'] for m in eligible),
                             successes=sum(s['success'] for op, s in zip(operations, samples)
                                           if key in op['comparable']))
    return dict(**rates(samples), behaviors={k: rates(v) for k, v in behaviors.items()},
                verdicts=dict(sum((Counter(s['verdicts']) for s in samples), Counter())), usage=measures)


def compare(paths):
    result = scope(paths)
    operations = result['operations']
    for op in operations:
        analyze(op)
    return dict(result, schema_version=1, divergent=sum(op['divergent'] for op in operations),
                common_success=sum(op['common_success'] for op in operations),
                summary=[summary(operations, i) for i in range(len(result['experiments']))])


def terminal(result):
    lines = [f"{len(result['operations'])} common operations, {result['divergent']} divergent, "
             f"{len(result['excluded'])} excluded"]
    for exp, stats in zip(result['experiments'], result['summary']):
        lines.append(f"{exp['id']} ({exp['profile']['model']}): {stats['rate']:.1%} success, "
                     f"{stats['completed']}/{stats['planned']} completed")
    return '\n'.join(lines)
