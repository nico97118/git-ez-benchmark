"""Plan and run a single profile against a deterministic selection."""
from dataclasses import dataclass
from pathlib import Path

from .execution import run
from .preparation import preflight
from .report import new_report, pin, finish, save
from .views import render
from .scenarios import select
from .storage import allocate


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
    repetitions = definition.get('repetitions', 1)
    if len(cases) * repetitions > limit:
        raise ValueError(f'Campaign exceeds maximum of {limit} executions')
    matrix = [{'scenario': data['id'], 'difficulty': data['difficulty'], 'operation': op['id'],
               'operation_type': op['type'], 'profile': profile['name'], 'repetition': repetition}
              for _, data, op in cases for repetition in range(1, repetitions + 1)]
    return Plan(definition, profile, cases, matrix)


def execute(root, plan):
    output = allocate(root, 'run')
    document = new_report(output.name, plan)
    save(output, document)
    print(f'Report: {output / "report.json"}', flush=True)
    try:
        context = preflight(root, plan.profile, plan.cases, plan.definition.get('execution', {}).get('timeout'))
    except Exception:
        document['error'] = 'preparation_failed'
        save(output, document)
        raise
    pin(document, context)
    references = {}
    for case, pinned in zip(plan.cases, context['cases'], strict=True):
        reference = pinned | {'executable': context['binary'],
                              'evaluation_revision': context['evaluation_revision'],
                              'evaluation_contract': context['evaluation_contract']}
        references[pinned['scenario'], pinned['operation']['id']] = (case, reference)
    for index, row in enumerate(document['cases'], 1):
        print(f'[{index}/{len(plan.matrix)}] {row["scenario"]} {row["operation"]} {row["profile"]}', flush=True)
        case, reference = references[row['scenario'], row['operation']]
        row['state'] = 'running'
        save(output, document)
        try:
            record = run(root, *case, plan.profile, campaign=output.name,
                         output=output / 'artifacts' / row['id'], reference=reference)
            finish(row, record)
        except (Exception, KeyboardInterrupt):
            row['state'] = 'interrupted'
            save(output, document)
            raise
        save(output, document)
    render(output / 'report.json')
    return output
