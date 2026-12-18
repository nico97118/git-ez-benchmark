"""Offline legacy import. Never infer a full corpus from a partial campaign."""
import hashlib
import json
import os
import shutil
from pathlib import Path
import yaml
from .common import dump, git, identifier, read
from .storage import configuration, digest, limits, register, safe_path, result_directories, allocate_campaign


def history(root):
    """Reconstruct definition fingerprints from immutable Git blobs, without checkout."""
    inventories = {}
    for revision in git(root, 'rev-list', '--all').splitlines():
        entries = git(root, 'ls-tree', '-r', '--name-only', revision, '--', 'scenarios').splitlines()
        manifests = [name for name in entries if name.endswith('/scenario.yaml')]
        cases = []
        for manifest in manifests:
            directory = str(Path(manifest).parent)
            files = {name[len(directory)+1:]: git_bytes(root, revision, name) for name in entries if name.startswith(directory + '/')}
            data = yaml.safe_load(files['scenario.yaml'])
            def fp(subdir=''):
                h = hashlib.sha256()
                for name in sorted(files):
                    if subdir and not name.startswith(subdir + '/'):
                        continue
                    relative = name[len(subdir)+1:] if subdir else name
                    h.update(relative.encode()); h.update(b'\0' + files[name] + b'\0')
                return h.hexdigest()
            cases.append({'data': data, 'scenario_fingerprint': fp(), 'evaluation_fingerprint': fp('evaluation')})
        inventories.setdefault(digest(cases), cases)
    return list(inventories.values())


def git_bytes(root, revision, name):
    import subprocess
    from .common import clean_env
    return subprocess.run(['git', '-C', str(root), 'show', revision + ':' + name], env=clean_env(), check=True, capture_output=True).stdout


def tree_digest(directory):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(directory, followlinks=False):
        dirs.sort()
        for name in sorted(dirs + files):
            p = Path(base) / name
            h.update(p.relative_to(directory).as_posix().encode() + b'\0')
            h.update(str(p.lstat().st_mode & 0o777).encode() + b'\0')
            if p.is_symlink():
                h.update(os.readlink(p).encode())
            elif p.is_file():
                h.update(p.read_bytes())
    return h.hexdigest()


def legacy_reference(campaign, records, inventories):
    matrix = campaign['matrix']
    observed = {(r['scenario'], r['operation']) for r in matrix}
    candidates = []
    for inventory in inventories:
        expected = {(x['data']['id'], op['id']) for x in inventory for op in x['data']['operations']}
        if observed != expected:
            continue
        definitions = {x['data']['id']: x for x in inventory}
        if all(r.get('scenario_fingerprint') == definitions[r['scenario']['id']]['scenario_fingerprint'] and
               r.get('evaluation_fingerprint') == definitions[r['scenario']['id']]['evaluation_fingerprint'] for r in records):
            candidates.append(inventory)
    if len(candidates) != 1:
        raise ValueError('Complete original corpus inventory cannot be established uniquely')
    binary_ids = {(r.get('executable', {}).get('version'), r.get('executable', {}).get('sha256')) for r in records}
    if len(binary_ids) != 1:
        raise ValueError('Missing or mixed executable identity')
    binary = dict(zip(('version', 'sha256'), next(iter(binary_ids))))
    if not all(binary.values()):
        raise ValueError('Missing executable version or SHA-256')
    cases, revisions, contracts = [], set(), set()
    corpus = {'schema_version': 1, 'cases': cases}
    for item in candidates[0]:
        data = item['data']
        for op in data['operations']:
            subset = [r for r in records if (r['scenario']['id'], r['operation']['id']) == (data['id'], op['id'])]
            if not subset:
                raise ValueError('Missing initial/reference evidence for a case')
            variants = []
            for r in subset:
                e = r['_evaluation']
                if not e or not r.get('initial') or not r.get('resolution'):
                    raise ValueError('Incomplete evaluation or initial-state evidence')
                revisions.add(e.get('evaluator_fingerprint')); contracts.add(e.get('contract_fingerprint'))
                env, ee = r['environment'], e['environment']
                def image(v):
                    return {k: v[k] for k in ('id', 'architecture', 'os')} | {'git_version': env['git_version']}
                variants.append({'scenario': data['id'], 'name': data['name'], 'difficulty': data['difficulty'],
                                 'language': data['language'], 'conflict_expected': data['expectations']['conflict_expected'],
                                 'operation': op, 'scenario_fingerprint': item['scenario_fingerprint'],
                                 'evaluation_fingerprint': item['evaluation_fingerprint'], 'initial': r['initial'],
                                 'limits': limits(data, r['profile'], r['resolution']['timeout_seconds'], corpus=corpus),
                                 'resolution_image': image(env), 'evaluation_image': image(ee)})
            if any(v != variants[0] for v in variants):
                raise ValueError('Conflicting reference conditions in historical campaign')
            cases.append(variants[0])
    if len(revisions) != 1 or len(contracts) != 1 or None in revisions or None in contracts:
        raise ValueError('Mixed or missing evaluator identity')
    corpus.update(evaluation_revision=next(iter(revisions)), evaluation_contract=next(iter(contracts)))
    return corpus, binary


def managed(path, filename):
    file = path / filename
    if path.is_symlink() or file.is_symlink() or not file.is_file():
        return False
    try:
        record = read(file)
        if not isinstance(record, dict) or record.get('id') != path.name or record.get('schema_version') != 1:
            return False
        required = {'scenario','operation','profile','created','isolated'} if filename == 'metadata.json' else {'definition','profiles','matrix','runs'}
        return required <= record.keys() and (filename != 'metadata.json' or record['isolated'] is True)
    except (ValueError,OSError):
        return False


def migrate(root, apply=False, prune=False):
    if prune and not apply:
        raise ValueError('--prune requires --apply; preview first without either flag')
    base = Path(root) / 'results'
    if base.is_symlink():
        raise ValueError('Results root must not be a symlink')
    inventories = history(root)
    actions, migrated_runs, anchors = [], set(), []
    for group in result_directories(root):
        if (group / 'group.json').is_file():
            identity = read(group / 'group.json')
            corpus = {k:v for k,v in read(group.parent / 'corpus.json').items() if k != 'id'}
            if digest(corpus) != identity['corpus_id']:
                raise ValueError('Modified corpus manifest in migration destination')
            anchors.append((corpus, identity['executable']))
    from .reporting import run_record
    campaigns = [p for p in sorted(base.glob('campaign-*')) if managed(p, 'campaign.json')]
    for path in campaigns:
        path = safe_path(root, path)
        try:
            campaign = read(path / 'campaign.json')
            if campaign.get('id') != path.name:
                raise ValueError('Campaign ID does not match directory')
            sources, records = [], []
            for link in campaign['runs']:
                source = safe_path(root, link['id'])
                if source.parent != base or not (source / 'metadata.json').is_file():
                    raise ValueError('Missing legacy run')
                r = run_record(source)
                if r.get('id') != source.name:
                    raise ValueError('Run ID does not match directory')
                records.append(r | {'_evaluation': r.get('evaluation')}); sources.append(source)
            corpus, executable = legacy_reference(campaign, records, inventories)
        except (ValueError, KeyError, OSError, json.JSONDecodeError) as error:
            actions.append({'source': path.name, 'action': 'delete-unclassifiable', 'reason': str(error)})
            continue
        anchors.append((corpus, executable))
        action = {'source': path.name, 'action': 'migrate', 'runs': len(sources), 'corpus_id': digest(corpus)}
        actions.append(action)
        if not apply:
            migrated_runs.update(p.name for p in sources)
            continue
        group = register(root, corpus, executable)
        destination = group / 'campaigns' / path.name
        action['destination'] = str(destination.relative_to(base))
        if destination.exists():
            receipt_path = destination / 'migration.json'
            if not receipt_path.is_file():
                raise ValueError('Unverified migration destination already exists')
            receipt = read(receipt_path)
            if receipt.get('campaign_digest') != tree_digest(path) or receipt.get('run_digests') != {p.name: tree_digest(p) for p in sources}:
                raise ValueError('Original artifacts changed after migration')
            migrated_runs.update(p.name for p in sources)
            if prune:
                shutil.rmtree(path)
                for source in sources:
                    if source.exists():
                        shutil.rmtree(source)
            continue
        destination.parent.mkdir(exist_ok=True)
        # Raw artifacts are copied byte-for-byte and verified before metadata is extended.
        try:
            shutil.copytree(path, destination, symlinks=True)
            if tree_digest(path) != tree_digest(destination):
                raise RuntimeError('Campaign copy verification failed')
            for source, r in zip(sources, records):
                target = destination / 'runs' / source.name
                shutil.copytree(source, target, symlinks=True)
                if tree_digest(source) != tree_digest(target):
                    raise RuntimeError('Run copy verification failed')
                metadata = read(target / 'metadata.json')
                shutil.copy2(target / 'metadata.json', target / 'migration-original-metadata.json')
                case = next(c for c in corpus['cases'] if (c['scenario'], c['operation']['id']) == (r['scenario']['id'], r['operation']['id']))
                metadata['reference'] = case | {'executable': executable, 'evaluation_revision': corpus['evaluation_revision'],
                                              'evaluation_contract': corpus['evaluation_contract']}
                metadata['evaluation_revision'] = corpus['evaluation_revision']
                dump(target / 'metadata.json', metadata)
            shutil.copy2(destination / 'campaign.json', destination / 'migration-original-campaign.json')
            campaign.update(corpus_id=digest(corpus), group_id=group.name, comparative=True, executable=executable,
                            configurations={name: configuration(p, corpus) for name, p in campaign['profiles'].items()})
            campaign['runs'] = [link | {'path': 'runs/' + link['id']} for link in campaign['runs']]
            dump(destination / 'campaign.json', campaign)
            dump(destination / 'migration.json', {'source': path.name, 'verified_run_ids': [p.name for p in sources], 'campaign_digest': tree_digest(path), 'run_digests': {p.name: tree_digest(p) for p in sources}})
        except BaseException:
            # A failed migration never removes original evidence.
            shutil.rmtree(destination)
            raise
        migrated_runs.update(p.name for p in sources)
        if prune:
            shutil.rmtree(path)
            for source in sources:
                if source.exists():
                    shutil.rmtree(source)
    # A standalone run may join a uniquely proven corpus as an explicit partial
    # experiment. This does not claim its original launch covered that corpus.
    anchors = list({(digest(c),digest(b)):(c,b) for c,b in anchors}.values())
    for source in sorted(base.glob('run-*')):
        if source.name in migrated_runs or not managed(source, 'metadata.json'):
            continue
        source = safe_path(root, source)
        try:
            r = run_record(source)
            if r['id'] != source.name:
                continue
            matches = []
            for corpus, binary in anchors:
                if any(r.get('executable',{}).get(k) != binary[k] for k in ('version','sha256')):
                    continue
                for case in corpus['cases']:
                    if (r['scenario']['id'],r['operation']['id']) != (case['scenario'],case['operation']['id']):
                        continue
                    e = r.get('evaluation') or {}
                    if (all(r.get(k) == case[k] for k in ('scenario_fingerprint','evaluation_fingerprint','initial'))
                        and limits(r['scenario'], r['profile'], r.get('resolution', {}).get('timeout_seconds'), corpus=corpus) == case['limits']
                        and r.get('environment',{}).get('id') == case['resolution_image']['id']
                        and e.get('environment',{}).get('id') == case['evaluation_image']['id']
                        and e.get('evaluator_fingerprint') == corpus['evaluation_revision']
                        and e.get('contract_fingerprint') == corpus['evaluation_contract']):
                        matches.append((corpus,binary,case))
            if len(matches) != 1:
                continue
        except (KeyError,ValueError,OSError):
            continue
        corpus,binary,case = matches[0]
        action = {'source':source.name,'action':'migrate-partial','corpus_id':digest(corpus),
                  'reason':'Exact case, binary and execution conditions match one proven corpus; excluded from global KPI'}
        actions.append(action); migrated_runs.add(source.name)
        if not apply:
            continue
        group = register(root,corpus,binary)
        campaign_id = 'campaign-import-' + source.name
        destination = group / 'campaigns' / campaign_id
        action['destination'] = str(destination.relative_to(base))
        source_digest = tree_digest(source)
        if destination.exists():
            if read(destination / 'migration.json').get('run_digest') != source_digest:
                raise ValueError('Standalone migration destination conflicts with original')
        else:
            context = {'group':group,'corpus':corpus,'binaries':{r['profile']['name']:binary}}
            row = {'scenario':case['scenario'],'operation':case['operation']['id'],'operation_type':case['operation']['type'],
                   'difficulty':case['difficulty'],'profile':r['profile']['name'],'repetition':1}
            _, campaign = allocate_campaign(context,{'name':'imported-single','repetitions':1},{r['profile']['name']:r['profile']},[row],campaign_id)
            try:
                target = destination / 'runs' / source.name
                shutil.copytree(source,target,symlinks=True)
                if tree_digest(target) != source_digest:
                    raise RuntimeError('Standalone run copy verification failed')
                metadata = read(target / 'metadata.json')
                shutil.copy2(target / 'metadata.json', target / 'migration-original-metadata.json')
                metadata.update(campaign=campaign_id,evaluation_revision=corpus['evaluation_revision'],
                                reference=case | {'executable':binary,'evaluation_revision':corpus['evaluation_revision'],
                                                  'evaluation_contract':corpus['evaluation_contract']})
                dump(target / 'metadata.json',metadata)
                campaign['comparative'] = False
                campaign['runs'] = [{'id':source.name,'matrix_index':0,'path':'runs/'+source.name}]
                dump(destination / 'campaign.json',campaign)
                dump(destination / 'migration.json',{'source':source.name,'run_digest':source_digest,'association':'unique-matching-case-not-original-full-corpus'})
            except BaseException:
                shutil.rmtree(destination)
                raise
        if prune:
            shutil.rmtree(source)
    # Unclassifiable *managed* run/campaign directories only. Other evidence is untouched.
    deletions = []
    for path in sorted(base.iterdir()):
        if path.is_symlink() or not path.is_dir():
            continue
        file = 'metadata.json' if path.name.startswith('run-') else 'campaign.json' if path.name.startswith('campaign-') else None
        if not file or not managed(path, file) or path.name in migrated_runs:
            continue
        if any(a['source'] == path.name and a['action'].startswith('migrate') for a in actions):
            continue
        try:
            if read(path / file).get('id') != path.name:
                continue
        except (ValueError, OSError):
            continue
        if not any(a['source'] == path.name for a in actions):
            actions.append({'source': path.name, 'action': 'delete-unclassifiable', 'reason': 'No proven complete corpus association'})
        deletions.append(safe_path(root, path))
    if apply:
        receipt = base / 'migrations' / (identifier('migration') + '.json')
        dump(receipt, {'schema_version': 1, 'applied': True, 'prune': prune, 'actions': actions})
        if prune:
            for path in deletions:
                shutil.rmtree(path)
    return {'applied': apply, 'prune': prune, 'actions': actions}
