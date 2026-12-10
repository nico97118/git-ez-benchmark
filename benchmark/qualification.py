"""Native Git reference/negative controls; no git-ez, credentials or model calls."""
import shutil
import tempfile
from pathlib import Path
from .common import clean_env, dump, fingerprint, identifier, inside, now, process
from .evaluation import evaluate_copy
from .workspace import delete_workspace, prepare


def integrate(repo, op, control, reference, timeout=60):
    def git(*args):
        return process(['git', '-C', repo, *args], env=clean_env(), timeout=timeout)
    if control == 'abstain':
        target = git('rev-parse', op['target'])['stdout'].strip()
        result = git('-c', 'merge.conflictStyle=diff3', 'merge', '--no-autostash', '--no-edit', target)
    else:
        result = git('merge', '--no-edit', op['target']) if op['type'] == 'merge' else git('rebase', op['target'])
    custom = control if isinstance(control, dict) else None
    if control == 'abstain':
        if not result['exit_code'] or not git('ls-files', '-u')['stdout']:
            raise RuntimeError('Expected native merge conflict for abstention reference')
        return True, 1
    if custom:
        control = 'reference'
    conflicted = bool(git('ls-files', '-u')['stdout'])
    conflict_stops = 0
    while result['exit_code'] and git('ls-files', '-u')['stdout']:
        conflict_stops += 1
        if conflict_stops > 30:
            raise RuntimeError('Qualification conflict-stop limit exceeded')
        if control == 'reference':
            if reference.suffix == '.patch':
                # The patch is applied to a clean selected side, avoiding conflict markers.
                git('checkout', '--ours', '--', '.')
                fixed = git('apply', str(reference))
            else:
                fixed = process(['sh', reference], cwd=repo, env=clean_env(), timeout=timeout)
        else:
            fixed = git('checkout', '--' + control, '--', '.')
        if fixed['exit_code'] or fixed['timeout']:
            raise RuntimeError('Control resolution failed: ' + fixed['stderr'])
        git('add', '-A')
        if op['type'] == 'merge':
            result = git('commit', '--no-edit')
        else:
            # A side control may legitimately make a commit empty.
            result = git('rebase', '--continue')
            if result['exit_code'] and not git('ls-files', '-u')['stdout']:
                if (Path(repo) / '.git/rebase-merge').exists() and not git('diff', '--cached', '--name-only')['stdout']:
                    result = git('rebase', '--skip')
    if result['exit_code'] or result['timeout']:
        raise RuntimeError('Native integration failed: ' + result['stderr'])
    if custom:
        invalid = process(['sh', custom['script']], cwd=repo, env=clean_env(), timeout=timeout)
        if invalid['exit_code'] or invalid['timeout']:
            raise RuntimeError('Invalid-resolution fixture failed: ' + invalid['stderr'])
    return conflicted, conflict_stops


def mandatory_success(evaluation):
    return not evaluation.get('error') and bool(evaluation['checks']) and all(c['status'] == 'PASS' for c in evaluation['checks'] if c.get('mandatory', True))


def qualify(root, directory, data):
    report = {'schema_version': 1, 'scenario': data['id'], 'scenario_fingerprint': fingerprint(directory), 'created': now(), 'operations': [], 'status': 'PASS'}
    for op in data['operations']:
        record = {'operation': op['id'], 'controls': [], 'status': 'PASS'}
        workspaces = []
        try:
            first, repo, initial = prepare(root, directory, data, op)
            workspaces.append(first)
            second, _, repeated = prepare(root, directory, data, op)
            workspaces.append(second)
            if initial != repeated:
                raise ValueError('Repeated preparation differs')
            record['deterministic'] = True
            record['initial'] = initial
            abstention = data['expectations'].get('arbitration_required')
            if not abstention and not data['evaluation'].get('reference'):
                raise ValueError('Qualification requires a known valid reference resolution')
            reference = None if abstention else inside(directory, data['evaluation']['reference'])
            positive = 'abstain' if abstention else 'reference'
            for control in [positive, *data['evaluation']['negative_controls']]:
                workspace, controlled_repo, before = prepare(root, directory, data, op)
                workspaces.append(workspace)
                effective_control = (control | {'script': str(inside(directory, control['script']))}) if isinstance(control, dict) else control
                conflicts, stops = integrate(controlled_repo, op, effective_control, reference)
                if conflicts != data['expectations']['conflict_expected']:
                    raise ValueError('Native conflict expectation differs')
                with tempfile.TemporaryDirectory(prefix='ez-qualify-') as temporary:
                    copied = Path(temporary) / 'repository'
                    shutil.copytree(controlled_repo, copied, symlinks=True)
                    evaluation = evaluate_copy(root, copied, directory, data, op, before)
                if evaluation.get('error') or any(c['status'] == 'ERROR' for c in evaluation['checks']):
                    valid = False
                elif control == positive:
                    valid = mandatory_success(evaluation)
                else:
                    valid = any(c['category'] == 'functional' and c['status'] == 'FAIL' and c.get('mandatory', True) for c in evaluation['checks'])
                record['controls'].append({'control': control, 'expected': 'PASS' if control == positive else 'FUNCTIONAL_FAILURE',
                                           'status': 'PASS' if valid else 'FAIL', 'conflict_stops': stops, 'evaluation': evaluation})
                if not valid:
                    record['status'] = 'FAIL'
        except Exception as error:
            record['status'] = 'FAIL'
            record['error'] = str(error)
        finally:
            for workspace in workspaces:
                delete_workspace(root, workspace)
        report['operations'].append(record)
        if record['status'] != 'PASS':
            report['status'] = 'FAIL'
    destination = Path(root) / 'results' / identifier('qualification')
    destination.mkdir(parents=True)
    dump(destination / 'qualification.json', report)
    return destination, report
