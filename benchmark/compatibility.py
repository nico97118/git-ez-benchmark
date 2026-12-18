"""Match explicit experiments using only their validated portable reports."""
from collections import defaultdict
from datetime import datetime

from .report import load_report


def experiment(doc):
    return {key: doc[key] for key in (
        'id', 'created', 'kind', 'source', 'profile', 'binary', 'settings_digest',
        'endpoint_digest', 'network', 'audit_contract', 'execution_contract',
        'evaluation_revision', 'timeout_override') if key in doc}


def differences(items):
    return {key: 'unknown' if any(key not in item for item in items) else 'different'
            for key in sorted(set().union(*items))
            if any(key not in item or item[key] != items[0][key] for item in items)}


def group(doc):
    if 'binary' not in doc:
        raise ValueError(f"{doc['id']}: preparation did not finish")
    groups = defaultdict(list)
    for row in doc['cases']:
        groups[row['scenario'], row['operation']].append(row)
    return groups


def exclusions(groups):
    reasons = []
    identities = set()
    for rows in groups:
        if not rows:
            reasons.append('absent')
        elif not any(r['state'] == 'completed' for r in rows):
            reasons.append('no completed result')
        elif any(not r.get('evaluation_image', {}).get('id') for r in rows if r['state'] == 'completed'):
            reasons.append('unknown evaluation image')
        else:
            reasons.append(None)
            identities.update((r['functional_digest'], r['operation_type'], r['expected'])
                              for r in rows if r['state'] == 'completed')
    if len(identities) > 1:
        reasons = [reason or 'different functional identity' for reason in reasons]
    return reasons


def scope(paths):
    if len(paths) < 2:
        raise ValueError('Compare at least two reports')
    docs = [load_report(path) for path in paths]
    sources = {}
    for path, doc in zip(paths, docs):
        source = doc.get('source', doc['id'])
        if source in sources:
            raise ValueError(f'Duplicate launch {source}: {sources[source]} and {path}')
        sources[source] = path
    if len({d['id'] for d in docs}) != len(docs):
        raise ValueError('Duplicate report ID')
    dates = [datetime.fromisoformat(d['created']) for d in docs]
    if any(date.tzinfo is None for date in dates):
        raise ValueError('Report creation time requires a timezone')
    latest = max(range(len(docs)), key=lambda i: (dates[i], docs[i]['id']))
    indexes = [group(doc) for doc in docs]
    operations, excluded = [], []
    for key in sorted(set().union(*indexes)):
        groups = [index.get(key, []) for index in indexes]
        item = dict(scenario=key[0], operation=key[1])
        reasons = exclusions(groups)
        if any(reasons):
            excluded.append(dict(item, reasons=reasons))
            continue
        row = groups[latest][0]
        labels = ('difficulty', 'language', 'tags', 'expected', 'operation_type')
        settings = ('limits', 'check_digest', 'resolution_image')
        metadata = [{k: rows[0][k] for k in labels} for rows in groups]
        configs = [{k: rows[0].get(k) for k in settings} for rows in groups]
        operations.append(dict(item, **metadata[latest], groups=groups,
                               reclassified=sorted(differences(metadata)),
                               differences=differences(configs)))
    if not operations:
        details = [f"{item['scenario']}/{item['operation']} ({doc['id']}): {reason}"
                   for item in excluded for doc, reason in zip(docs, item['reasons']) if reason]
        raise ValueError('No common operations\n' + '\n'.join(details))
    experiments = [experiment(doc) for doc in docs]
    configs = [{k: v for k, v in e.items() if k not in ('id', 'created', 'source')} for e in experiments]
    return dict(experiments=experiments, differences=differences(configs),
                classification=docs[latest]['id'], operations=operations, excluded=excluded)
