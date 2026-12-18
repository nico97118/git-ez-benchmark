"""Repository-local command line interface."""
import argparse
import json
import sys
import jsonschema
import yaml
from pathlib import Path
from .common import read
from .storage import locate
from .scenarios import discover, load, operation, profiles, scenario, select, behavior


def selection_options(command):
    command.add_argument('--id', dest='ids', action='append')
    command.add_argument('--difficulty', type=int, choices=range(1, 6), action='append')
    command.add_argument('--language')
    command.add_argument('--tag', dest='tags', action='append')
    command.add_argument('--behavior', choices=['clean', 'resolution', 'arbitration'])
    command.add_argument('--operation', dest='operations', action='append')


def filters(args):
    if args.language is not None and not args.language.strip():
        raise ValueError('Language cannot be empty')
    return {key: getattr(args, key) for key in
            ('ids', 'difficulty', 'language', 'tags', 'behavior', 'operations') if getattr(args, key)}


def parser():
    p = argparse.ArgumentParser(description='Isolated functional benchmark for git-ez-go')
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    commands = p.add_subparsers(dest='command', required=True)
    listing = commands.add_parser('list')
    selection_options(listing)
    show = commands.add_parser('show')
    show.add_argument('scenario')
    for name in ['prepare', 'reset']:
        sub = commands.add_parser(name)
        sub.add_argument('scenario')
        sub.add_argument('--operation', default='merge')
    run = commands.add_parser('run', help='Run one profile against selected operations')
    run.add_argument('scenario', nargs='?', help='Single scenario (defaults to merge)')
    selection_options(run)
    run.add_argument('--campaign', type=Path)
    run.add_argument('--profile', required=True, action='append', metavar='NAME')
    run.add_argument('--profiles', type=Path)
    run.add_argument('--dry-run', action='store_true')
    run.add_argument('--max-executions', type=int)
    qualify = commands.add_parser('qualify')
    qualify.add_argument('scenario', nargs='?')
    qualify.add_argument('--all', action='store_true')
    evaluate = commands.add_parser('evaluate')
    evaluate.add_argument('result')
    import_audit = commands.add_parser('import-audit', help='Append an offline audit import from retained evidence')
    import_audit.add_argument('result')
    report = commands.add_parser('report')
    report.add_argument('result')
    report.add_argument('--json', action='store_true')
    report.add_argument('--group-by', choices=['model', 'provider', 'version', 'scenario', 'difficulty', 'operation'])
    commands.add_parser('groups', help='List corpus/git-ez groups available for model comparisons')
    migrate = commands.add_parser('migrate-results', help='Preview legacy import and unclassifiable run cleanup')
    migrate.add_argument('--apply', action='store_true')
    migrate.add_argument('--prune', action='store_true')
    compare = commands.add_parser('compare')
    compare.add_argument('left')
    compare.add_argument('right')
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == 'list':
            for _, data, op in select(root, filters(args)):
                print(f"{data['id']}  {op['id']}  level={data['difficulty']}  {data['language']}  "
                      f"{behavior(data)}  {data['name']}")
        elif args.command == 'show':
            directory, data = scenario(root, args.scenario)
            print(json.dumps(data, indent=2))
            print((directory / 'README.md').read_text())
        elif args.command in {'prepare', 'reset'}:
            directory, data = scenario(root, args.scenario)
            op = operation(data, args.operation)
            from .workspace import manual
            _, repo, _ = manual(root, directory, data, op, reset=args.command == 'reset')
            print(f'NON-ISOLATED manual debugging workspace: {repo}')
            print(f'cd {repo}\ngit ez {op["type"]} {op["target"]}')
        elif args.command == 'qualify':
            from .qualification import qualify
            if bool(args.scenario) == bool(args.all):
                raise ValueError('Choose a scenario or --all')
            selected = discover(root) if args.all else [scenario(root, args.scenario)]
            failed = False
            for directory, data in selected:
                output, document = qualify(root, directory, data)
                print(f'{data["id"]}: {document["status"]} ({output})', flush=True)
                failed |= document['status'] != 'PASS'
            return int(failed)
        elif args.command == 'run':
            from .campaign import execute, expand
            from .views import terminal
            definition = (load(root, args.campaign, 'campaign') if args.campaign
                          else {'schema_version': 2, 'name': 'cli'})
            criteria = filters(args)
            if args.scenario is not None:
                if args.ids:
                    raise ValueError('Use either a positional scenario or --id')
                criteria['ids'] = [args.scenario]
                if not args.campaign:
                    operations = criteria.pop('operations', ['merge'])
                    if len(operations) != 1:
                        raise ValueError('Use --id to select multiple operations')
                    criteria['operation_id'] = operations[0]
            if not criteria and not args.campaign:
                raise ValueError('Specify a scenario, filters or --campaign')
            if len(args.profile) != 1:
                raise ValueError('Specify exactly one --profile')
            name = args.profile[0]
            configured = profiles(root, args.profiles)
            if name not in configured:
                raise ValueError('Unknown profile: ' + name)
            plan = expand(root, definition, configured[name], args.max_executions, filters=criteria)
            print(f'Total planned executions: {len(plan.matrix)}')
            if args.dry_run:
                print(json.dumps(plan.matrix, indent=2))
                return 0
            for row in plan.matrix:
                print(f"  {row['scenario']} {row['operation']} #{row['repetition']} {row['profile']}")
            sys.stdout.flush()
            output = execute(root, plan)
            document = read(output / 'report.json')
            print(terminal(document))
            return int(document['summary']['success'] != len(plan.matrix))
        elif args.command == 'evaluate':
            from .evaluation import evaluate
            output = locate(root, args.result)
            metadata = read(output / 'metadata.json')
            directory, data = scenario(root, metadata['scenario']['id'])
            document = evaluate(root, output, directory, data)
            print(json.dumps(document, indent=2))
            return int(document['status'] != 'SUCCESS')
        elif args.command == 'import-audit':
            from .audit import reimport
            print(json.dumps(reimport(locate(root, args.result)), indent=2))
        elif args.command == 'report':
            if Path(args.result).is_file():
                from .views import render
                print(render(Path(args.result)))
                return 0
            from .reporting import report, terminal
            output = locate(root, args.result)
            if (output / 'group.json').is_file():
                from .comparison import generate
                group, document = generate(root, output)
                print(json.dumps(document, indent=2) if args.json else f'{document["model_count"]} models, {document["configuration_count"]} configurations\n{group / "report.html"}\n{group / "report.json"}')
            else:
                document = report(root, output, args.group_by)
                print(json.dumps(document, indent=2) if args.json else terminal(document))
        elif args.command == 'groups':
            from .storage import result_directories
            for output in result_directories(root):
                if (output / 'group.json').is_file():
                    print(output.relative_to(root / 'results'))
        elif args.command == 'migrate-results':
            from .migration import migrate
            print(json.dumps(migrate(root, args.apply, args.prune), indent=2))
        elif args.command == 'compare':
            from .reporting import compare
            from .storage import group_of
            if group_of(locate(root, args.left)) is None or group_of(locate(root, args.right)) is None:
                raise ValueError('Migrate legacy campaigns first; use report GROUP for the full model comparison')
            print(json.dumps(compare(root, locate(root, args.left), locate(root, args.right)), indent=2))
    except (ValueError, KeyError, OSError, RuntimeError, jsonschema.ValidationError, yaml.YAMLError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
