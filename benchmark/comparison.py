"""Offline comparison of all models/configurations in one immutable group."""
from collections import defaultdict
from pathlib import Path
from .common import dump, read, redact
from .storage import (configuration, digest, group_of, limits, linked_run, locate,
                      safe_path, validate)
from .reporting import aggregate, run_record
from . import metrics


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


def reference_errors(record, case, identity, config, corpus):
    errors = []
    if configuration(record['profile']) != {k:config[k] for k in ('provider','model','endpoint','network','settings')}:
        errors.append('configuration differs from campaign')
    if record.get('executable') and any(record['executable'].get(k) != identity['executable'][k] for k in ('version','sha256')):
        errors.append('executable differs from group')
    for key in ('scenario_fingerprint', 'evaluation_fingerprint', 'initial'):
        if record.get(key) != case[key]:
            errors.append(key + ' differs from corpus')
    env = record.get('environment', {})
    if env and any(env.get(k) != case['resolution_image'][k] for k in ('id','architecture','os')):
        errors.append('resolution environment differs from corpus')
    resolution = record.get('resolution')
    if resolution and limits(record['scenario'], record['profile'], resolution.get('timeout_seconds')) != case['limits']:
        errors.append('execution limits differ from corpus')
    evaluation = record.get('evaluation')
    if evaluation:
        if any(evaluation.get(k) != expected for k, expected in (
                ('evaluation_fingerprint', case['evaluation_fingerprint']),
                ('evaluator_fingerprint', corpus['evaluation_revision']),
                ('contract_fingerprint', corpus['evaluation_contract']))):
            errors.append('evaluation revision differs from corpus')
        if evaluation.get('environment', {}).get('id') != case['evaluation_image']['id']:
            errors.append('evaluation image differs from corpus')
    return errors


def group_report(root, value):
    group, identity, corpus = load_group(root, value)
    cases = {(c['scenario'], c['operation']['id']): c for c in corpus['cases']}
    if not cases or len(cases) != len(corpus['cases']):
        raise ValueError('Empty or duplicate corpus cases')
    configurations, planned, observations = {}, defaultdict(list), defaultdict(list)
    runs, excluded, campaigns, seen_runs, inputs = [], [], [], set(), []
    for path in sorted((group / 'campaigns').glob('*')):
        if path.is_symlink():
            raise ValueError('Symlink campaign directory')
        if not (path / 'campaign.json').is_file():
            continue
        path = safe_path(root, path)
        campaign = read(path / 'campaign.json')
        if campaign.get('group_id') != identity['id'] or campaign.get('corpus_id') != corpus['id']:
            raise ValueError('Campaign group identity mismatch')
        eligible = validate_matrix(campaign, cases)
        inputs.append({'campaign': path.name, 'manifest_fingerprint': digest(campaign)})
        if not eligible:
            excluded.append({'campaign': path.name, 'reason': 'Voluntarily partial/debug campaign', 'planned': len(campaign['matrix'])})
            continue
        campaigns.append({'id': path.name, 'planned': len(campaign['matrix']), 'path': str(path.relative_to(group))})
        cids = {}
        for name, profile in campaign['profiles'].items():
            config = configuration(profile)
            cid = digest(config)
            if campaign.get('configurations', {}).get(name) != config:
                raise ValueError('Campaign configuration identity was modified')
            configurations.setdefault(cid, {'id': cid, **config, 'aliases': [], 'campaign_ids': []})
            if name not in configurations[cid]['aliases']:
                configurations[cid]['aliases'].append(name)
            configurations[cid]['campaign_ids'].append(path.name)
            cids[name] = cid
        for row in campaign['matrix']:
            planned[cids[row['profile']]].append(row)
        linked_slots = set()
        for link in campaign['runs']:
            index = link['matrix_index']
            if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index < len(campaign['matrix']) or index in linked_slots:
                raise ValueError('Invalid or duplicate campaign matrix index')
            if link['id'] in seen_runs:
                raise ValueError('Run linked more than once')
            seen_runs.add(link['id']); linked_slots.add(index)
            row = campaign['matrix'][index]; cid = cids[row['profile']]
            target = linked_run(root, path, link)
            if not (target / 'metadata.json').is_file():
                continue
            if (target / 'metadata.json').is_symlink():
                raise ValueError('Symlink run metadata')
            record = run_record(target)
            if record['id'] != link['id'] or (record['scenario']['id'],record['operation']['id']) != (row['scenario'],row['operation']):
                raise ValueError('Run identity/case does not match its planned slot')
            case = cases[(row['scenario'],row['operation'])]
            diagnostics = reference_errors(record, case, identity, configurations[cid], corpus)
            # Compare only identity fields; display attributes are excluded by this helper.
            if diagnostics:
                record['status'] = 'INFRASTRUCTURE_ERROR'
                record['evaluation'] = None
            observations[cid].append((row, record))
            checks = (record.get('evaluation') or {}).get('checks', [])
            runs.append({'id': record['id'], 'campaign': path.name, 'configuration_id': cid,
                         'scenario': row['scenario'], 'operation': row['operation'], 'repetition': row['repetition'],
                         'status': record['status'], 'path': str(target.relative_to(group)),
                         'repository': str((target / 'repository').relative_to(group)) if (target / 'repository').is_dir() else None,
                         'diagnostics': diagnostics, 'metrics': metrics.values(record.get('resolution',{}), record.get('evaluation')),
                         'failed_checks': [redact({k:c[k] for k in ('id','category','description','status','diagnostic') if k in c}) for c in checks if c['status'] != 'PASS']})
            inputs.append({'run': record['id'], 'record_fingerprint': digest(record)})
    output_configs = []
    def summary(cid, selector=lambda row: True):
        rows = [r for r in planned[cid] if selector(r)]
        records = [r for row,r in observations[cid] if selector(row)]
        return aggregate(records, len(rows))
    for cid, config in configurations.items():
        by_case = [{'scenario': key[0], 'operation': key[1], 'summary': summary(cid, lambda r,key=key:(r['scenario'],r['operation'])==key)} for key in cases]
        def breakdown(field):
            values = sorted({str(c[field]) for c in cases.values()})
            return {value: summary(cid,lambda r,value=value: str(cases[(r['scenario'],r['operation'])][field])==value) for value in values}
        cohorts = {label: summary(cid,lambda r,conflict=conflict:cases[(r['scenario'],r['operation'])]['conflict_expected']==conflict)
                   for label,conflict in [('conflict_expected',True),('clean_controls',False)]}
        output_configs.append(config | {'summary':summary(cid), 'by_case':by_case,
                                        'by_difficulty':breakdown('difficulty'), 'by_language':breakdown('language'), 'cohorts':cohorts})
    output_configs.sort(key=lambda c:(c['model'],c['provider'],c['id']))
    public_cases = [{k:c[k] for k in ('scenario','name','difficulty','language','conflict_expected','scenario_fingerprint','evaluation_fingerprint')} |
                    {'operation':c['operation']['id']} for c in cases.values()]
    return {'schema_version':1,'kind':'group-comparison','id':identity['id'], 'corpus_id':corpus['id'],
            'executable':identity['executable'], 'configurations':output_configs, 'cases':public_cases,
            'campaigns':campaigns,'excluded_campaigns':excluded,'runs':runs,'inputs':inputs,
            'model_count':len({c['model'] for c in output_configs}), 'configuration_count':len(output_configs),
            'interpretation':'Descriptive results on the same complete planned corpus and shared execution limits. Missing runs remain in denominators; unavailable metrics are not zero.'}


def generate(root, value):
    group, _, _ = load_group(root, value)
    document = group_report(root, group)
    from .html_report import render
    validate(root, 'comparison', document)
    html = render(document)
    dump(group / 'report.json', document)
    temporary = group / 'report.html.tmp'
    temporary.write_text(html)
    temporary.replace(group / 'report.html')
    return group, document
