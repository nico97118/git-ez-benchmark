"""Evaluate saved resolutions without contacting the resolver or editing the source."""
from .common import now, read
from .contracts import evaluation_revision, functional_digest
from .evaluation import evaluate
from .report import finish, load_report, save
from .scenarios import scenario
from .storage import allocate, safe_path
from .views import render


def reevaluate(root, source):
    document = load_report(safe_path(root, source / 'report.json'))
    if document['kind'] != 'run' or document['id'] != source.name:
        raise ValueError('Select the original launch with retained repositories')
    output = allocate(root, 'evaluation')
    document.update(id=output.name, kind='reevaluation', source=source.name, created=now(),
                    evaluation_revision=evaluation_revision(root))
    classifications = {}
    for row in document['cases']:
        if row['state'] != 'completed':
            continue
        row['previous_status'] = row.pop('status')
        for field in ('observed', 'checks', 'integrated', 'functional', 'reason'):
            row.pop(field, None)
        usage = row['metrics']
        usage.pop('evaluation_seconds', None)
        row['state'] = 'unavailable'
        evidence = safe_path(root, source / 'artifacts' / row['id'])
        required = ('metadata.json', 'resolution.json')
        if (not safe_path(root, evidence / 'repository').is_dir()
                or not all(safe_path(root, evidence / name).is_file() for name in required)):
            row['reason'] = 'repository_unavailable'
            continue
        directory, data = scenario(root, row['scenario'])
        classifications[row['scenario']] = dict(difficulty=data['difficulty'], language=data['language'],
                                                tags=data.get('tags', []))
        metadata = read(safe_path(root, evidence / 'metadata.json'))
        if (metadata['id'] != row['id'] or metadata['scenario']['id'] != row['scenario'] or metadata['operation']['id'] != row['operation']
                or metadata['campaign'] != source.name):
            raise ValueError('Evidence does not match the selected execution')
        # The operation and its expected behavior belong to the original experiment.
        data = data | {'expectations': metadata['scenario']['expectations']}
        result = evaluate(root, evidence, directory, data, destination=output / 'artifacts' / row['id'])
        row['evaluation_fingerprint'] = result['evaluation_fingerprint']
        row['evaluation_image'] = result['environment']
        row['limits']['evaluation_timeout'] = data.get('timeouts', {}).get('evaluation', 60)
        row['functional_digest'] = functional_digest(
            row['problem_digest'], data, result['evaluation_fingerprint'],
            result['environment'], document['evaluation_revision'])
        finish(row, metadata | {'evaluation': result, 'status': result['status'],
                                'semantic_outcome': result['semantic_outcome']})
        row['metrics'].update(usage)
    # A missing repository may be the first repetition used to label an operation.
    for row in document['cases']:
        row.update(classifications.get(row['scenario'], {}))
    save(output, document)
    render(output / 'report.json')
    return output
