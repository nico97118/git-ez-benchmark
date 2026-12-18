"""Content-addressed benchmark groups and bounded, symlink-safe result lookup."""
import re
import jsonschema
from pathlib import Path
from . import contracts
from .common import digest, dump, identifier, inside, read, redact


def _split_settings(profile, corpus):
    """Reconstruct the original split between shared budgets and model settings."""
    version = contracts.EXECUTION_VERSION if corpus is None else corpus.get('execution_contract', 1)
    settings = profile.get('settings', {}).copy()
    keys = ['agentMaxTurns', 'agentMaxToolCalls']
    if version < 4:
        return {key: settings.pop(key, None) for key in keys}, settings

    # Git configuration keys are case-insensitive. Never let JSON key order pick a budget.
    names = {key.lower(): key for key in settings}
    if len(names) != len(settings):
        raise ValueError('Duplicate case-insensitive git-ez setting')
    if profile.get('check') and 'validationattempts' in names:
        keys.append('validationAttempts')
    budgets = {key: settings.pop(names.get(key.lower()), None) for key in keys}
    return budgets, settings


def configuration(profile, corpus=None):
    """Public identity; aliases, executable paths and credential variable names are not settings."""
    _, settings = _split_settings(profile, corpus)
    return redact({'provider': profile['provider'], 'model': profile['model'],
                   'endpoint': profile.get('endpoint'), 'network': profile.get('network', 'bridge'),
                   'settings': settings})


def limits(data, profile, timeout=None, *, corpus=None):
    budgets, _ = _split_settings(profile, corpus)
    return {'resolution_timeout': timeout or profile.get('timeout') or data.get('timeouts', {}).get('resolution', 300),
            'evaluation_timeout': data.get('timeouts', {}).get('evaluation', 60),
            'resources': {k: data.get('environment', {}).get(k, v) for k, v in {'cpus': 2, 'memory': '1g', 'pids': 256}.items()},
            'agent': budgets,
            'check': profile.get('check', [])}


def safe_path(root, relative):
    raw_base = Path(root).absolute() / 'results'
    base = Path(root).resolve() / 'results'
    if base.is_symlink():
        raise ValueError('Results root must not be a symlink')
    candidate = Path(relative)
    if candidate.is_absolute() and raw_base != base and candidate.is_relative_to(raw_base):
        candidate = base / candidate.relative_to(raw_base)
    candidate = candidate if candidate.is_absolute() else base / candidate
    # Check every component before resolving, including a symlink pointing inside.
    if '..' in candidate.parts:
        raise ValueError('Parent traversal is forbidden in result paths')
    try:
        parts = candidate.relative_to(base).parts
    except ValueError as error:
        raise ValueError('Result path escapes results directory') from error
    current = base
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ValueError('Symlinks are forbidden in result paths')
    return inside(base, candidate)


def result_directories(root):
    """Never recursively walk retained repositories or user-created artifacts."""
    base = Path(root) / 'results'
    if base.is_symlink():
        raise ValueError('Results root must not be a symlink')
    if not base.exists():
        return
    for top in sorted(base.iterdir()):
        if top.is_symlink() or not top.is_dir():
            continue
        if (top / 'metadata.json').is_file() or (top / 'campaign.json').is_file():
            yield safe_path(root, top)
        if not top.name.startswith('corpus-'):
            continue
        for group in sorted(top.glob('git-ez-*')):
            if group.is_symlink() or not (group / 'group.json').is_file():
                continue
            yield safe_path(root, group)
            for campaign in sorted((group / 'campaigns').glob('*')):
                if campaign.is_symlink() or not (campaign / 'campaign.json').is_file():
                    continue
                yield safe_path(root, campaign)
                for run in sorted((campaign / 'runs').glob('*')):
                    if not run.is_symlink() and (run / 'metadata.json').is_file():
                        yield safe_path(root, run)
    unclassified = base / 'unclassified'
    if unclassified.is_dir() and not unclassified.is_symlink():
        for run in sorted(unclassified.glob('run-*')):
            if not run.is_symlink() and (run / 'metadata.json').is_file():
                yield safe_path(root, run)


def locate(root, value):
    direct = safe_path(root, value)
    if direct.is_dir() and any((direct / file).is_file() for file in ('group.json', 'campaign.json', 'metadata.json')):
        return direct
    if Path(value).name != str(value):
        raise ValueError('Unknown result path: ' + str(value))
    matches = [p for p in result_directories(root) if p.name == str(value)]
    if len(matches) != 1:
        raise ValueError('Unknown or ambiguous result ID; use its relative path: ' + str(value))
    return matches[0]


def linked_run(root, campaign_path, entry):
    if 'path' in entry:
        path = safe_path(root, Path(campaign_path) / entry['path'])
        if path != Path(campaign_path).resolve() / 'runs' / entry['id']:
            raise ValueError('Campaign run link does not match its ID')
        return path
    try:
        return locate(root, entry['id'])
    except ValueError as error:
        if 'Unknown or ambiguous' not in str(error):
            raise
        # Legacy absent runs are meaningful missing matrix slots.
        return safe_path(root, entry['id'])


def validate(root, kind, document):
    jsonschema.validate(document, read(Path(root) / 'schemas' / (kind + '.schema.json')))


def register(root, corpus, executable):
    corpus = dict(corpus)
    corpus_id = digest(corpus)
    cdir = safe_path(root, 'corpus-' + corpus_id[:20])
    cdir.mkdir(parents=True, exist_ok=True)
    manifest = corpus | {'id': corpus_id}
    validate(root, 'corpus', manifest)
    if (cdir / 'corpus.json').exists():
        if read(cdir / 'corpus.json') != manifest:
            raise ValueError('Corpus identity collision or modified manifest')
    else:
        dump(cdir / 'corpus.json', manifest)
    binary = {k: executable[k] for k in ('version', 'sha256')}
    if not binary['version'] or not re.fullmatch('[a-f0-9]{64}', binary['sha256']):
        raise ValueError('Missing executable identity')
    label = re.sub('[^A-Za-z0-9._-]+', '-', binary['version']).strip('-')[:50] or 'version'
    gdir = cdir / ('git-ez-' + label + '-' + binary['sha256'][:20])
    gdir.mkdir(exist_ok=True)
    group = {'schema_version': 1, 'id': gdir.name, 'corpus_id': corpus_id, 'executable': binary}
    validate(root, 'group', group)
    if (gdir / 'group.json').exists():
        if read(gdir / 'group.json') != group:
            raise ValueError('Executable identity collision or modified group')
    else:
        dump(gdir / 'group.json', group)
    return gdir


def allocate_campaign(context, definition, profiles, matrix, campaign_id=None):
    campaign_id = campaign_id or identifier('campaign')
    output = context['group'] / 'campaigns' / campaign_id
    output.mkdir(parents=True)
    expected = {(c['scenario'], c['operation']['id']) for c in context['corpus']['cases']}
    configs = {name: configuration(profile, context['corpus']) for name, profile in profiles.items()}
    full = context['corpus'].get('scope') != 'individual' and all({(r['scenario'], r['operation']) for r in matrix if r['profile'] == name} == expected for name in profiles)
    record = {'schema_version': 1, 'id': campaign_id, 'definition': definition,
              'profiles': profiles, 'configurations': configs, 'matrix': matrix, 'runs': [],
              'corpus_id': read(context['group'] / 'group.json')['corpus_id'],
              'group_id': context['group'].name, 'comparative': full,
              'executable': next(iter(context['binaries'].values()))}
    dump(output / 'campaign.json', redact(record))
    return output, record


def group_of(path):
    for candidate in (Path(path), *Path(path).parents):
        if (candidate / 'group.json').is_file():
            return candidate
    return None
