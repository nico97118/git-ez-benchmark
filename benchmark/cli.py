"""Repository-local command line interface."""
import argparse
import json
import sys
import jsonschema
import yaml
from pathlib import Path
from .common import inside, read
from .scenarios import discover, load, operation, profiles, scenario


def parser():
    p = argparse.ArgumentParser(description='Isolated functional benchmark for git-ez-go')
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    commands = p.add_subparsers(dest='command', required=True)
    listing = commands.add_parser('list')
    listing.add_argument('--difficulty', type=int, choices=range(1, 6))
    listing.add_argument('--language')
    show = commands.add_parser('show')
    show.add_argument('scenario')
    for name in ['prepare', 'reset', 'run']:
        sub = commands.add_parser(name)
        sub.add_argument('scenario')
        sub.add_argument('--operation', default='merge')
        if name == 'run':
            sub.add_argument('--profile', required=True)
            sub.add_argument('--profiles', type=Path)
    qualify = commands.add_parser('qualify')
    qualify.add_argument('scenario', nargs='?')
    qualify.add_argument('--all', action='store_true')
    campaign = commands.add_parser('campaign')
    campaign.add_argument('definition', type=Path)
    campaign.add_argument('--profiles', type=Path)
    campaign.add_argument('--dry-run', action='store_true')
    campaign.add_argument('--max-executions', type=int)
    evaluate = commands.add_parser('evaluate')
    evaluate.add_argument('result')
    import_audit = commands.add_parser('import-audit', help='Append an offline audit import from retained evidence')
    import_audit.add_argument('result')
    report = commands.add_parser('report')
    report.add_argument('result')
    report.add_argument('--json', action='store_true')
    report.add_argument('--group-by', choices=['model', 'provider', 'version', 'scenario', 'difficulty', 'operation'])
    compare = commands.add_parser('compare')
    compare.add_argument('left')
    compare.add_argument('right')
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == 'list':
            for _, data in discover(root):
                if args.difficulty and args.difficulty != data['difficulty']:
                    continue
                if args.language and args.language != data['language']:
                    continue
                print(f"{data['id']}  level={data['difficulty']}  {data['language']}  {data['name']}")
        elif args.command == 'show':
            directory, data = scenario(root, args.scenario)
            print(json.dumps(data, indent=2))
            print((directory / 'README.md').read_text())
        elif args.command in {'prepare', 'reset', 'run'}:
            directory, data = scenario(root, args.scenario)
            op = operation(data, args.operation)
            if args.command == 'run':
                from .execution import run
                configured = profiles(root, args.profiles)
                output = run(root, directory, data, op, configured[args.profile])
                from .reporting import report, terminal
                document = report(root, output)
                print(terminal(document))
                return 0 if document['summary']['outcomes']['SUCCESS'] else 1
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
        elif args.command == 'campaign':
            from .campaign import execute, expand
            definition = load(root, args.definition, 'campaign')
            configured = profiles(root, args.profiles)
            matrix = expand(root, definition, configured, args.max_executions)
            print(f'Total planned executions: {len(matrix)}', flush=True)
            if args.dry_run:
                print(json.dumps(matrix, indent=2))
            else:
                output = execute(root, definition, configured, matrix)
                from .reporting import report, terminal
                document = report(root, output)
                print(terminal(document))
                return int(document['summary']['outcomes']['SUCCESS'] != len(matrix))
        elif args.command == 'evaluate':
            from .evaluation import evaluate
            output = inside(root / 'results', args.result)
            metadata = read(output / 'metadata.json')
            directory, data = scenario(root, metadata['scenario']['id'])
            document = evaluate(root, output, directory, data)
            print(json.dumps(document, indent=2))
            return int(document['status'] != 'SUCCESS')
        elif args.command == 'import-audit':
            from .audit import reimport
            print(json.dumps(reimport(inside(root / 'results', args.result)), indent=2))
        elif args.command == 'report':
            from .reporting import report, terminal
            document = report(root, inside(root / 'results', args.result), args.group_by)
            print(json.dumps(document, indent=2) if args.json else terminal(document))
        elif args.command == 'compare':
            from .reporting import compare
            print(json.dumps(compare(root, inside(root / 'results', args.left), inside(root / 'results', args.right)), indent=2))
    except (ValueError, KeyError, OSError, RuntimeError, jsonschema.ValidationError, yaml.YAMLError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
