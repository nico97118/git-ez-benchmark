"""Plan and run a single profile against a deterministic selection."""
from dataclasses import dataclass
from pathlib import Path

from .common import fingerprint
from .execution import run
from .preparation import preflight
from .report import finish, load_report, new_report, pin, save
from .views import render
from .scenarios import operation, profiles, scenario, select
from .storage import allocate, exclusive, locate, safe_path


@dataclass
class Plan:
    definition: dict
    profile: dict
    cases: list[tuple[Path, dict, dict]]
    matrix: list[dict]


def expand(root, definition, profile, max_executions=None, *, filters=None):
    limit = definition.get('execution', {}).get('max_executions', 100)
    if max_executions is not None:
        limit = max_executions
    if limit < 1:
        raise ValueError('Maximum executions must be positive')
    criteria = dict(definition.get('scenarios', {}), operations=definition.get('operations'))
    cases = select(root, criteria, filters or {})
    return _plan(definition, profile, cases, limit)


def _plan(definition, profile, cases, limit):
    repetitions = definition.get('repetitions', 1)
    if len(cases) * repetitions > limit:
        raise ValueError(f'Campaign exceeds maximum of {limit} executions')
    matrix = [{'scenario': data['id'], 'difficulty': data['difficulty'], 'operation': op['id'],
               'operation_type': op['type'], 'profile': profile['name'], 'repetition': repetition}
              for _, data, op in cases for repetition in range(1, repetitions + 1)]
    return Plan(definition, profile, cases, matrix)


def execute(root, plan):
    output = allocate(root, 'run')
    with exclusive(output):
        document = new_report(output.name, plan)
        save(output, document)
        print(f'Report: {output / "report.json"}', flush=True)
        try:
            context = preflight(root, plan.profile, plan.cases, document['timeout_override'])
        except Exception:
            document['error'] = 'preparation_failed'
            save(output, document)
            raise
        pin(document, context)
        save(output, document)
        return _run_pending(root, output, plan, context, document)


def _restore_plan(root, document, profile_path):
    name = document['profile']['name']
    configured = profiles(root, profile_path)
    if name not in configured:
        raise ValueError('Missing original profile: ' + name)
    rows = document['cases']
    # Reopen only the exact operations in the snapshot, never the original filters.
    selected = {}
    for row in rows:
        key = row['scenario'], row['operation']
        if key in selected:
            continue
        directory, data = scenario(root, row['scenario'])
        # Refuse modified setup scripts before preflight executes them.
        if fingerprint(directory) != row['scenario_fingerprint']:
            raise ValueError(f'Cannot resume: scenario or tests changed: {row["scenario"]}')
        selected[key] = (directory, data, operation(data, row['operation']))
    definition = {'repetitions': max(r['repetition'] for r in rows),
                  'execution': {'timeout': document['timeout_override']}}
    return _plan(definition, configured[name], list(selected.values()), len(rows))


def _verify(saved, current, label):
    changed = [key for key, value in current.items()
               if key not in ('created', 'cases', 'state') and (key not in saved or saved[key] != value)]
    if changed:
        raise ValueError(f'Cannot resume: {label} changed: {", ".join(changed)}')


def resume(root, name, profile_path=None):
    output = locate(root, name)
    with exclusive(output):
        document = load_report(output / 'report.json')
        required = {'binary', 'selection_digest', 'profile_digest', 'timeout_override'}
        if (document['kind'] != 'run' or document['id'] != name or 'error' in document
                or not required.issubset(document)):
            raise ValueError('Resume requires an original launch with completed preflight')
        rows = document['cases']
        pending = [row for row in rows if row['state'] == 'pending']
        running = [row for row in rows if row['state'] == 'running']
        if not pending and not running:
            raise ValueError('No pending executions')
        if running:
            # With no live writer, a started call may already have been billed.
            for row in running:
                row['state'] = 'interrupted'
            save(output, document)
            if not pending:
                render(output / 'report.json')
                return output
        for row in pending:
            if safe_path(root, output / 'artifacts' / row['id']).exists():
                raise ValueError(f'Unexpected evidence for pending {row["id"]}')
        plan = _restore_plan(root, document, profile_path)
        current = new_report(name, plan)
        _verify(document, current, 'launch')
        context = preflight(root, plan.profile, plan.cases, document['timeout_override'])
        pin(current, context)
        _verify(document, current, 'launch')
        for saved, candidate in zip(rows, current['cases'], strict=True):
            _verify(saved, candidate, saved['id'])
        return _run_pending(root, output, plan, context, document)


def _run_pending(root, output, plan, context, document):
    references = {}
    for case, pinned in zip(plan.cases, context['cases'], strict=True):
        reference = pinned | {'executable': context['binary'],
                              'evaluation_revision': context['evaluation_revision'],
                              'evaluation_contract': context['evaluation_contract']}
        references[pinned['scenario'], pinned['operation']['id']] = (case, reference)
    for index, row in enumerate(document['cases'], 1):
        if row['state'] != 'pending':
            continue
        print(f'[{index}/{len(plan.matrix)}] {row["scenario"]} {row["operation"]} {row["profile"]}', flush=True)
        case, reference = references[row['scenario'], row['operation']]
        row['state'] = 'running'
        save(output, document)
        try:
            record = run(root, *case, plan.profile, campaign=output.name,
                         output=output / 'artifacts' / row['id'], reference=reference)
            result = row.copy()
            finish(result, record)
        except (Exception, KeyboardInterrupt):
            row['state'] = 'interrupted'
            save(output, document)
            raise
        row.update(result)
        save(output, document)
    render(output / 'report.json')
    return output
