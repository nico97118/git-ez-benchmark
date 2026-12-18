"""Per-operation evidence shared by individual and comparative reports."""
from collections import Counter, defaultdict
from statistics import mean, median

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
