"""Sequential Cartesian expansion; explicit opt-in invocation, no retries."""
from pathlib import Path
from .common import dump, fingerprint, identifier, now, read, redact
from .execution import run
from .scenarios import select


def expand(root, definition, profiles, max_executions=None, *, filters=None):
    limit = max_executions if max_executions is not None else definition.get('execution', {}).get('max_executions', 100)
    if limit < 1:
        raise ValueError('Maximum executions must be positive; use --dry-run to preview')
    criteria = dict(definition.get('scenarios', {}), operations=definition.get('operations'))
    cases = select(root, criteria, filters or {})
    repetitions = definition.get('repetitions', 1)
    if len(cases) * repetitions * len(definition['profiles']) > limit:
        raise ValueError(f'Campaign exceeds maximum of {limit} executions')
    matrix = []
    for path, data, op in cases:
        row = {'scenario': data['id'], 'difficulty': data['difficulty'], 'operation': op['id'],
               'operation_type': op['type'], 'scenario_fingerprint': fingerprint(path),
               'evaluation_fingerprint': fingerprint(path / 'evaluation')}
        for name in definition['profiles']:
            if name not in profiles:
                raise ValueError('Unknown profile: ' + name)
            for repetition in range(1, repetitions + 1):
                matrix.append(dict(row, profile=name, repetition=repetition))
    return matrix


def execute(root, definition, profiles, matrix):
    from .storage import allocate_campaign
    from .preparation import preflight
    active = {name: profiles[name] for name in definition['profiles']}
    context = preflight(root, active, definition.get('execution', {}).get('timeout'))
    output, record = allocate_campaign(context, definition, active, matrix)
    from .scenarios import scenario, operation
    for index, row in enumerate(matrix, 1):
        print(f'[{index}/{len(matrix)}] {row["scenario"]} {row["operation"]} {row["profile"]}', flush=True)
        directory, data = scenario(root, row['scenario'])
        run_id = identifier('run')
        record['runs'].append({'matrix_index': index - 1, 'id': run_id, 'path': 'runs/' + run_id})
        dump(output / 'campaign.json', redact(record))
        run(root, directory, data, operation(data, row['operation']), active[row['profile']], output.name,
            definition.get('execution', {}).get('timeout'), context=context, output_parent=output / 'runs', run_id=run_id)
    from .reporting import report
    dump(output / 'summary.json', report(root, output))
    return output
