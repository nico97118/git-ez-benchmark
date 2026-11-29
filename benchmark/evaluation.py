"""Independent offline evaluation on disposable copies, with append-only records."""
import json
import shutil
import tempfile
from pathlib import Path
import jsonschema
from .common import dump, fingerprint, identifier, inside, now, read, redact
from .execution import DEFAULT_IMAGE, Docker, inspect_repository
from .storage import evaluation_revision


def check(check_id, category, description, condition, diagnostic=''):
    return {'id': check_id, 'category': category, 'description': description,
            'status': 'PASS' if condition else 'FAIL', 'diagnostic': diagnostic}


def parse_checks(root, output):
    document = json.loads(output)
    jsonschema.validate(document, read(Path(root) / 'schemas/evaluation.schema.json'))
    checks = document['checks']
    ids = [c['id'] for c in checks]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate evaluation check IDs')
    if any(c['category'] not in {'validity', 'functional', 'reference'} for c in checks):
        raise ValueError('Scenario scripts cannot supply engine-owned Git checks')
    if not any(c['category'] == 'functional' and c.get('mandatory', True) and c['status'] != 'SKIPPED' for c in checks):
        raise ValueError('Evaluation requires at least one mandatory functional check')
    return checks


def classify(resolution, evaluation):
    if resolution.get('cleanup_error'):
        return 'INFRASTRUCTURE_ERROR'
    if resolution.get('timeout'):
        return 'TIMEOUT'
    if resolution.get('exit_code') in {125, 126, 127}:
        return 'INFRASTRUCTURE_ERROR'
    # Only validated, consistent public attribution refines an external failure.
    from .metrics import failure_origin
    origin = failure_origin(resolution)
    if resolution.get('exit_code') != 0 and origin in {'configuration', 'internal'}:
        return 'INFRASTRUCTURE_ERROR'
    if resolution.get('exit_code') != 0 and origin == 'provider':
        return 'PROVIDER_ERROR'
    if resolution.get('provider_error') is True:
        return 'PROVIDER_ERROR'
    if resolution.get('exit_code') != 0:
        return 'RESOLUTION_FAILED'
    if evaluation is None:
        return 'EVALUATION_ERROR'
    mandatory = [c for c in evaluation['checks'] if c.get('mandatory', True)]
    if evaluation.get('error') or any(c['status'] in {'ERROR', 'SKIPPED'} for c in mandatory):
        return 'EVALUATION_ERROR'
    if any(c['category'] == 'git' and c['status'] != 'PASS' for c in mandatory):
        return 'RESOLUTION_FAILED'
    if any(c['status'] == 'FAIL' for c in mandatory):
        return 'FUNCTIONAL_FAILURE'
    if not any(c['category'] == 'functional' for c in mandatory):
        return 'EVALUATION_ERROR'
    return 'SUCCESS'


def git_checks(docker, repo, initial, op, expectations):
    final = inspect_repository(docker, repo)
    checks = [check('git-index', 'git', 'No unresolved index entries', not final['unmerged']),
              check('git-operation', 'git', 'No unfinished integration', not final['unfinished']),
              check('git-branch', 'git', 'Initial branch remains checked out', final['branch'] == op['checkout'])]
    target_ref = 'refs/heads/' + op['target']
    target = initial['refs'][target_ref]
    checks.append(check('git-target', 'git', 'Target branch preserved', final['refs'].get(target_ref) == target))
    ancestors = [('git-upstream', target)]
    if op['type'] == 'merge':
        ancestors.append(('git-feature', initial['head']))
    for name, commit in ancestors:
        result = docker.run(['git', 'merge-base', '--is-ancestor', commit, 'HEAD'], repo)
        if result['exit_code'] not in {0, 1} or result['timeout']:
            raise RuntimeError('Ancestry inspection failed')
        checks.append(check(name, 'git', 'Expected integrated ancestry', result['exit_code'] == 0))
    if expectations.get('clean_worktree', True):
        checks.append(check('git-clean', 'git', 'Clean working tree', not final['status'], final['status']))
    return checks, final


def evaluate_copy(root, repo, directory, data, op, initial, reference=None):
    requirements = data.get('environment', {})
    docker = Docker(requirements.get('evaluation_image', requirements.get('image', DEFAULT_IMAGE)), requirements)
    result = {'schema_version': 1, 'created': now(), 'evaluation_fingerprint': fingerprint(Path(directory) / 'evaluation'),
              'checks': [], 'environment': {}, 'isolated': True,
              'evaluator_fingerprint': evaluation_revision(root),
              'contract_fingerprint': fingerprint(Path(root) / 'schemas/evaluation.schema.json'),
              'reference_similarity': {'available': False, 'value': None, 'note': 'Optional structural similarity is not scored'}}
    try:
        result['environment'] = docker.inspect()
        if reference and (result['environment']['id'] != reference['evaluation_image']['id']
                          or result['evaluation_fingerprint'] != reference['evaluation_fingerprint']
                          or result['evaluator_fingerprint'] != reference['evaluation_revision']
                          or result['contract_fingerprint'] != reference['evaluation_contract']):
            raise ValueError('Evaluation reference changed since preflight')
        docker.image = result['environment']['id']
        result['checks'], result['git_state'] = git_checks(docker, repo, initial, op, data['expectations'])
        evaldir = Path(directory) / 'evaluation'
        entry = inside(directory, data['evaluation']['entrypoint'])
        if not entry.is_relative_to(evaldir.resolve()):
            raise ValueError('Evaluation entrypoint must be inside evaluation/')
        # Evaluation has no credential environment and Docker network is always none.
        execution = docker.run(['sh', '/evaluation/' + str(entry.relative_to(evaldir.resolve()))], repo,
                               [(evaldir, '/evaluation', True)], network='none',
                               timeout=data.get('timeouts', {}).get('evaluation', 60))
        result['execution'] = execution
        try:
            result['checks'].extend(parse_checks(root, execution['stdout']))
        except (ValueError, jsonschema.ValidationError) as error:
            result['error'] = 'Invalid evaluation output: ' + str(error)
        if execution['exit_code'] or execution['timeout'] or execution.get('cleanup_error'):
            result['error'] = 'Evaluation process failed, timed out or could not be cleaned up'
    except Exception as error:
        result['error'] = str(error)
    return result


def evaluate(root, output, directory, data):
    output = Path(output)
    metadata = read(output / 'metadata.json')
    evaluations = output / 'evaluations'
    evaluations.mkdir(exist_ok=True)
    record = evaluations / identifier('evaluation')
    record.mkdir()
    # symlinks=True: never follow model-created links while copying on the host.
    with tempfile.TemporaryDirectory(prefix='ez-evaluation-') as temporary:
        repo = Path(temporary) / 'repository'
        shutil.copytree(output / 'repository', repo, symlinks=True)
        reference = metadata.get('reference') if fingerprint(directory) == metadata['scenario_fingerprint'] else None
        result = evaluate_copy(root, repo, directory, data, metadata['operation'], metadata['initial'], reference)
    resolution = read(output / 'resolution.json') if (output / 'resolution.json').exists() else {'exit_code': 125}
    if (output / 'latest-audit.json').exists():
        pointer = read(output / 'latest-audit.json')
        resolution['audit'] = read(output / 'audit-imports' / pointer['id'] / 'audit.json')
    from .audit import consistency
    from .metrics import integration_complete
    result['audit_consistency_diagnostics'] = consistency(resolution.get('audit'), resolution, result.get('git_state'), metadata['operation'],
                                                        integration_complete({'evaluation': result}) if not result.get('error') else None, metadata['profile'])
    if resolution.get('audit'):
        resolution['audit']['consistency_diagnostics'] = result['audit_consistency_diagnostics']
    result['status'] = classify(resolution, result)
    result['id'] = record.name
    result['scenario_fingerprint'] = fingerprint(directory)
    result['original_scenario_fingerprint'] = metadata['scenario_fingerprint']
    dump(record / 'evaluation.json', redact(result))
    # The latest pointer is separate; historical records and resolution metadata stay immutable.
    dump(output / 'latest-evaluation.json', {'id': record.name, 'status': result['status']})
    return result
