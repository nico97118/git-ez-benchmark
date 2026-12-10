"""Explicit denominators, failures and matched-pair compatibility."""
from collections import Counter, defaultdict
from pathlib import Path
from .common import read, inside
from .storage import linked_run
from . import metrics as audit_metrics
from .compatibility import compatibility
from .outcomes import OUTCOMES, classify, execution_status, evaluation_status, recorded_execution, semantic_outcome



def run_record(path):
    metadata = read(path / 'metadata.json')
    stored_execution = recorded_execution(metadata)
    evaluation = None
    expected = metadata.get('evaluation_fingerprint')
    candidates = []
    latest = read(path / 'latest-evaluation.json').get('id') if (path / 'latest-evaluation.json').exists() else None
    for candidate in (path / 'evaluations').glob('*/evaluation.json'):
        if candidate.is_symlink() or candidate.parent.is_symlink():
            raise ValueError('Symlink evaluation record')
        record = read(candidate)
        if expected and record.get('evaluation_fingerprint') != expected:
            continue
        if metadata.get('scenario_fingerprint') and record.get('scenario_fingerprint') != metadata['scenario_fingerprint']:
            continue
        if metadata.get('evaluation_revision') and record.get('evaluator_fingerprint') != metadata['evaluation_revision']:
            continue
        candidates.append((candidate.parent.name == latest, record.get('created', ''), candidate.parent.name, record))
    if candidates:
        evaluation = max(candidates, key=lambda item: item[:3])[3]
    if not expected and (path / 'latest-evaluation.json').exists():
        latest = read(path / 'latest-evaluation.json')
        evaluation = read(inside(path / 'evaluations', latest['id']) / 'evaluation.json')
    metadata['evaluation'] = evaluation
    if (path / 'latest-audit.json').exists():
        pointer = read(path / 'latest-audit.json')
        metadata.setdefault('resolution', {})['audit'] = read(inside(path / 'audit-imports', pointer['id']) / 'audit.json')
    metadata['evaluation_status'] = evaluation_status(evaluation)
    from .audit import consistency
    if metadata.get('resolution', {}).get('audit'):
        observed = metadata['resolution']['audit']
        observed['consistency_diagnostics'] = consistency(observed, metadata['resolution'], (evaluation or {}).get('git_state'), metadata['operation'],
                                                         audit_metrics.integration_complete(metadata) if evaluation and not evaluation.get('error') else None, metadata['profile'])
    metadata['original_status'] = metadata.get('status')
    resolution = metadata.get('resolution', {'exit_code': 125})
    metadata['execution_status'] = execution_status(resolution, stored_execution)
    metadata['status'] = classify(resolution, evaluation, stored_execution)
    observed = semantic_outcome(resolution, evaluation, metadata['status'])
    if observed:
        metadata['semantic_outcome'] = observed
    return metadata


def stats(values):
    return audit_metrics.stats(values)


def aggregate(records, planned):
    counts = Counter(r['status'] for r in records)
    semantic = Counter(r['semantic_outcome'] for r in records if r.get('semantic_outcome'))
    evaluable, functional = 0, 0
    for r in records:
        e = r.get('evaluation')
        if r['status'] == 'INFRASTRUCTURE_ERROR' or not e or e.get('error'):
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
            **({'semantic_outcomes': dict(semantic)} if semantic else {}),
            'end_to_end_success': {'numerator': counts['SUCCESS'], 'denominator': planned, 'rate': counts['SUCCESS'] / planned if planned else None},
            'functional_success_among_evaluable': {'numerator': functional, 'denominator': evaluable, 'rate': functional / evaluable if evaluable else None},
            'resolution_seconds': stats(durations), 'metrics': metrics,
            'observability': audit_metrics.aggregate(records, planned),
            'interpretation': 'Descriptive observations; small samples are not statistically conclusive.'}


def report(root, path, group=None):
    path = Path(path)
    if (path / 'metadata.json').exists():
        record = run_record(path)
        return {'id': path.name, 'summary': aggregate([record], 1), 'run': record}
    campaign = read(path / 'campaign.json')
    paths = [linked_run(root, path, r) for r in campaign['runs']]
    records = [run_record(p) for p in paths if (p / 'metadata.json').exists()]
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


def compare(root, left_path, right_path):
    def records(path):
        campaign_path = Path(path)
        c = read(campaign_path / 'campaign.json')
        groups = defaultdict(list)
        from .storage import group_of
        reference = None
        if group_of(campaign_path):
            from .compatibility import load_group, validate_matrix
            _, identity, corpus = load_group(root, campaign_path)
            cases = {(case['scenario'], case['operation']['id']): case for case in corpus['cases']}
            validate_matrix(c, cases)
            reference = identity, corpus, cases
        for row in c['matrix']:
            groups[(row['scenario'], row['operation'])]  # Preserve planned-but-missing pairs.
        for r in c['runs']:
            path = linked_run(root, campaign_path, r)
            if (path / 'metadata.json').exists():
                record = run_record(path)
                row = c['matrix'][r['matrix_index']]
                record['_repetition'] = row['repetition']
                record['_profile'] = row['profile']
                if reference:
                    from .compatibility import reference_errors
                    from .storage import configuration
                    identity, corpus, cases = reference
                    record['_reference_errors'] = reference_errors(
                        record, cases[(row['scenario'], row['operation'])], identity,
                        configuration(c['profiles'][row['profile']]), corpus)
                    if record['_reference_errors']:
                        record['status'] = 'INFRASTRUCTURE_ERROR'
                groups[(record['scenario']['id'], record['operation']['id'])].append(record)
        return c, groups
    from .storage import group_of
    left_group, right_group = group_of(left_path), group_of(right_path)
    if left_group != right_group:
        raise ValueError('Cannot compare different corpus or executable groups')
    lc, left = records(left_path)
    rc, right = records(right_path)
    pairs = []
    for pair in sorted(set(left) | set(right)):
        a, b = left.get(pair, []), right.get(pair, [])
        differences = sorted({d for x in a for y in b for d in compatibility(x, y)} |
                             {d for record in a + b for d in record.get('_reference_errors', [])})
        if not a or not b:
            differences.append('missing executions on one or both sides')
        lp = sum((r['scenario'], r['operation']) == pair for r in lc['matrix'])
        rp = sum((r['scenario'], r['operation']) == pair for r in rc['matrix'])
        if len(a) != lp or len(b) != rp:
            differences.append('incomplete execution matrix')
        # Metric pairing is unambiguous only for one profile per side. Match the
        # declared repetition slot; missing slots never shift later observations.
        left_profiles = {row['profile'] for row in lc['matrix'] if (row['scenario'], row['operation']) == pair}
        right_profiles = {row['profile'] for row in rc['matrix'] if (row['scenario'], row['operation']) == pair}
        mixed = len(left_profiles) > 1 or len(right_profiles) > 1
        amap = {r['_repetition']: r for r in a} if not mixed else {}
        bmap = {r['_repetition']: r for r in b} if not mixed else {}
        matched = sorted(set(amap) & set(bmap))
        usable = [i for i in matched if not compatibility(amap[i], bmap[i])
                  and not amap[i].get('_reference_errors') and not bmap[i].get('_reference_errors')]
        paired = audit_metrics.paired([amap[i] for i in usable], [bmap[i] for i in usable], max(lp, rp))
        paired['matching'] = 'repetition within scenario-operation; one profile per campaign side'
        paired['diagnostics'] = ['Multiple profiles per side prevent unambiguous metric pairing'] if mixed else []
        aa = {((r.get('resolution', {}).get('audit') or {}).get('state', 'missing')) for r in a}
        bb = {((r.get('resolution', {}).get('audit') or {}).get('state', 'missing')) for r in b}
        left_summary, right_summary = aggregate(a, lp), aggregate(b, rp)
        paired['coverage_differs'] = aa != bb or len(a) != len(b) or any(
            left_summary['observability']['metrics'][name]['coverage'] != right_summary['observability']['metrics'][name]['coverage']
            for name in audit_metrics.NAMES)
        pairs.append({'scenario': pair[0], 'operation': pair[1], 'compatible': not differences,
                      'differences': differences, 'left': left_summary, 'right': right_summary, 'paired_observability': paired})
    return {'left': Path(left_path).name, 'right': Path(right_path).name, 'matched_pairs': pairs,
            'compatible': all(p['compatible'] for p in pairs),
            'note': 'Compare matched cases within one corpus and executable group; model configurations are separate comparison axes.'}


def terminal(document):
    if 'summary' not in document:
        return str(document)
    s = document['summary']
    lines = [f"{document['id']}: {s['completed']}/{s['planned']} completed ({s['missing']} missing)"]
    lines.extend(f'  {k}: {v}' for k, v in s['outcomes'].items())
    lines.extend(f'  {k}: {v}' for k, v in sorted(s.get('semantic_outcomes', {}).items()))
    for label, name in [('End-to-end success', 'end_to_end_success'), ('Functional success among evaluable', 'functional_success_among_evaluable')]:
        rate = s[name]
        lines.append(f"  {label}: {rate['numerator']}/{rate['denominator']}")
    observed = s.get('observability')
    if observed:
        lines.append(f"  Valid audits: {observed['states']['valid']}/{s['planned']}")
        integration = observed['integration_completion']
        lines.append(f"  Verified integration: {integration['numerator']}/{integration['denominator']}")
        for name in ['resolution.attempts', 'llm.model_calls', 'input_tokens', 'output_tokens', 'total_tokens', 'git_ez_seconds', 'model_seconds']:
            m = observed['metrics'][name]
            stat = m['complete']['statistics']
            median = stat['median'] if stat else 'unavailable'
            c = m['coverage']
            lines.append(f"  {name}: median={median}; complete {c['complete']}/{s['planned']}, partial {c['partial']}, unavailable {c['unavailable']}")
        failures = observed['failure_categories']
        lines.append('  Structured failures: ' + ', '.join(f'{name}={count}' for name, count in failures.items()))
    lines.append(s['interpretation'])
    if document.get('groups'):
        for key, summary in document['groups'].items():
            rate = summary['end_to_end_success']
            lines.append(f"  {key}: {rate['numerator']}/{rate['denominator']} end-to-end successes")
    return '\n'.join(lines)
