"""Plan and run a single profile against a deterministic selection."""
from dataclasses import dataclass
from pathlib import Path

from .common import dump, identifier, redact
from .execution import run
from .preparation import preflight
from .reporting import report, run_record
from .report import new_report, pin, finish, save
from .views import render
from .scenarios import select
from .storage import allocate_campaign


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
    timeout = plan.definition.get('execution', {}).get('timeout')
    profile = plan.profile
    context = preflight(root, profile, plan.cases, timeout)
    output, record = allocate_campaign(context, plan.definition, {profile['name']: profile}, plan.matrix)
    document = new_report(output.name, plan)
    pin(document, context)
    corpus = context['corpus']
    binary = context['binaries'][profile['name']]
    references = {}
    for case, pinned in zip(plan.cases, corpus['cases'], strict=True):
        reference = pinned | {'executable': {k: binary[k] for k in ('version', 'sha256')},
                              'evaluation_revision': corpus['evaluation_revision'],
                              'evaluation_contract': corpus['evaluation_contract']}
        references[pinned['scenario'], pinned['operation']['id']] = (case, reference)
    for index, row in enumerate(plan.matrix):
        print(f'[{index + 1}/{len(plan.matrix)}] {row["scenario"]} {row["operation"]} {row["profile"]}', flush=True)
        case, reference = references[row['scenario'], row['operation']]
        run_id = identifier('run')
        record['runs'].append({'matrix_index': index, 'id': run_id, 'path': 'runs/' + run_id})
        dump(output / 'campaign.json', redact(record))
        run(root, *case, profile, campaign=output.name, output=output / 'runs' / run_id, reference=reference)
        finish(document['cases'][index], run_record(output / 'runs' / run_id))
    save(output, document)
    render(output / 'report.json')
    dump(output / 'summary.json', report(root, output))
    return output
