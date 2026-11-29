"""Sequential Cartesian expansion; explicit opt-in invocation, no retries."""
from pathlib import Path
from .common import dump, fingerprint, identifier, now, read, redact
from .execution import run
from .scenarios import discover, load


def expand(root, definition, profiles, max_executions=None):
    limit = max_executions if max_executions is not None else definition.get('execution', {}).get('max_executions', 100)
    if limit < 1:
        raise ValueError('Maximum executions must be positive; use --dry-run to preview')
    selected = definition.get('scenarios', {})
    scenarios = [(path, data) for path, data in discover(root)
                 if (not selected.get('ids') or data['id'] in selected['ids'])
                 and (not selected.get('difficulty') or data['difficulty'] in selected['difficulty'])
                 and (not selected.get('language') or data['language'] == selected['language'])]
    missing = set(selected.get('ids', [])) - {s['id'] for _, s in scenarios}
    if missing:
        raise ValueError('Unknown/filtered scenario IDs: ' + ', '.join(sorted(missing)))
    matrix = []
    for path, data in scenarios:
        for op in data['operations']:
            if definition.get('operations') and op['type'] not in definition['operations']:
                continue
            for name in definition['profiles']:
                if name not in profiles:
                    raise ValueError('Unknown profile: ' + name)
                for repetition in range(1, definition.get('repetitions', 1) + 1):
                    if len(matrix) >= limit:
                        raise ValueError(f'Campaign exceeds maximum of {limit} executions')
                    matrix.append({'scenario': data['id'], 'difficulty': data['difficulty'], 'operation': op['id'], 'operation_type': op['type'], 'profile': name, 'repetition': repetition,
                                   'scenario_fingerprint': fingerprint(path), 'evaluation_fingerprint': fingerprint(path / 'evaluation')})
    if not matrix:
        raise ValueError('Campaign selects no executions')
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
