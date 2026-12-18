"""Repository-local command line interface."""
import argparse
import json
import sys
import jsonschema
import yaml
from pathlib import Path
from .common import read
from .storage import locate, safe_path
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
    resume = commands.add_parser('resume', help='Run only never-started cases of an interrupted launch')
    resume.add_argument('result', metavar='RUN_ID')
    resume.add_argument('--profiles', type=Path)
    qualify = commands.add_parser('qualify')
    qualify.add_argument('scenario', nargs='?')
    qualify.add_argument('--all', action='store_true')
    evaluate = commands.add_parser('evaluate')
    evaluate.add_argument('result')
    import_audit = commands.add_parser('import-audit', help='Append an offline audit import from retained evidence')
    import_audit.add_argument('result')
    import_audit.add_argument('case', help='Case ID in this launch')
    compare = commands.add_parser('compare', help='Compare two or more independent launches')
    compare.add_argument('reports', nargs='+', metavar='RUN_OR_PATH')
    compare.add_argument('--output', type=Path, help='HTML destination (default: ./comparison.html)')
    compare.add_argument('--force', action='store_true', help='Replace an existing HTML destination')
    compare.add_argument('--json', action='store_true', help='Write only comparison JSON to stdout')
    report = commands.add_parser('report')
    report.add_argument('result')
    report.add_argument('--json', action='store_true')
    return p


def report_path(root, name):
    path = Path(name)
    return path if path.is_file() else locate(root, name) / 'report.json'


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
        elif args.command in ('resume', 'evaluate'):
            from .views import terminal
            if args.command == 'resume':
                from .campaign import resume
                output = resume(root, args.result, args.profiles)
            else:
                from .reevaluation import reevaluate
                output = reevaluate(root, locate(root, args.result))
            document = read(output / 'report.json')
            print(terminal(document))
            return int(document['summary']['success'] != document['summary']['planned'])
        elif args.command == 'import-audit':
            from .audit import reimport
            from .report import load_report
            source = locate(root, args.result)
            document = load_report(source / 'report.json')
            if document['kind'] != 'run' or not any(row['id'] == args.case for row in document['cases']):
                raise ValueError('Unknown case in launch')
            evidence = safe_path(root, source / 'artifacts' / args.case)
            for name in ('resolution.json', 'audit-imports'):
                safe_path(root, evidence / name)
            print(json.dumps(reimport(evidence), indent=2))
        elif args.command == 'compare':
            from .comparison import compare, terminal
            if args.json and (args.output or args.force):
                raise ValueError('--output and --force apply only to HTML')
            paths = [report_path(root, name) for name in args.reports]
            result = compare(paths)
            if args.json:
                print(json.dumps(result, indent=2, allow_nan=False))
            else:
                from .comparison_view import render
                output = args.output or Path('comparison.html')
                render(result, paths, output, args.force)
                print(terminal(result))
                print(output.absolute())
        elif args.command == 'report':
            from .report import load_report
            from .views import render, terminal
            path = report_path(root, args.result)
            document = load_report(path)
            if args.json:
                print(json.dumps(document, indent=2))
            else:
                print(terminal(document))
                print(render(path))
    except KeyboardInterrupt:
        print('Interrupted', file=sys.stderr)
        return 130
    except (ValueError, KeyError, OSError, RuntimeError, jsonschema.ValidationError, yaml.YAMLError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
