"""Deterministic infrastructure coverage. Docker tests are explicitly opt-in."""
import ast
import copy
import re
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import jsonschema
import yaml
from benchmark.common import (clean_env, dump, fingerprint, git, inside, process, read,
                              redact, identifier)
from benchmark.scenarios import discover, load, operation, profiles, scenario
from benchmark.workspace import delete_workspace, manual, prepare, state
from benchmark.campaign import expand
from benchmark.evaluation import classify, parse_checks
from benchmark.execution import Docker, binary_metadata
from benchmark.reporting import aggregate, compatibility

ROOT = Path(__file__).resolve().parent.parent


class InfrastructureTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        (self.root / 'workspaces').mkdir()
        self.directory, self.data = scenario(ROOT, '002')
        self.op = operation(self.data, 'merge')

    def tearDown(self):
        self.temporary.cleanup()

    def prepared(self):
        return prepare(self.root, self.directory, self.data, self.op)

    def test_discovery_and_validation(self):
        discovered = discover(ROOT)
        self.assertTrue({'python', 'c', 'cpp', 'shell'} <= {data['language'] for _, data in discovered})
        self.assertEqual(len(discovered), len({data['id'] for _, data in discovered}))
        with self.assertRaises(ValueError):
            scenario(ROOT, 'missing')
        bad = copy.deepcopy(self.data)
        bad['difficulty'] = 8
        path = self.root / 'bad.yaml'
        path.write_text(yaml.safe_dump(bad))
        with self.assertRaises(jsonschema.ValidationError):
            load(ROOT, path, 'scenario')
        bad['difficulty'] = 2
        bad['unknown'] = True
        path.write_text(yaml.safe_dump(bad))
        with self.assertRaises(jsonschema.ValidationError):
            load(ROOT, path, 'scenario')

    def test_deterministic_preparation_all_scenarios(self):
        for directory, data in discover(ROOT):
            with self.subTest(scenario=data['id']):
                op = data['operations'][0]
                _, a, initial = prepare(self.root, directory, data, op)
                _, b, repeated = prepare(self.root, directory, data, op)
                self.assertEqual(initial, repeated)
                self.assertEqual(git(a, 'config', 'rerere.enabled'), 'false')
                self.assertEqual(git(a, 'rev-parse', 'HEAD'), git(b, 'rev-parse', 'HEAD'))

    def test_reset_recreates_not_repairs(self):
        workspace, repo, initial = manual(self.root, self.directory, self.data, self.op)
        (repo / 'contamination').write_text('junk')
        git(repo, 'config', 'ez.model', 'contaminated')
        git(repo, 'branch', 'contaminated')
        (repo / '.git/rr-cache').mkdir()
        with self.assertRaises(ValueError):
            manual(self.root, self.directory, self.data, self.op)
        _, replaced, repeated = manual(self.root, self.directory, self.data, self.op, reset=True)
        self.assertEqual(initial, repeated)
        self.assertFalse((replaced / 'contamination').exists())
        self.assertFalse((replaced / '.git/rr-cache').exists())
        self.assertEqual(git(replaced, 'config', '--get', 'ez.model', check=False), '')

    def test_workspace_path_safety(self):
        for path in ['../outside', self.root, '/']:
            with self.assertRaises(ValueError):
                inside(self.root / 'workspaces', path)
        unknown = self.root / 'workspaces/not-managed'
        unknown.mkdir()
        with self.assertRaises(ValueError):
            delete_workspace(self.root, unknown)
        workspace, _, _ = self.prepared()
        link = self.root / 'workspaces/link'
        link.symlink_to(workspace)
        with self.assertRaises(ValueError):
            delete_workspace(self.root, link)
        delete_workspace(self.root, workspace)
        self.assertFalse(workspace.exists())

    def test_workspace_root_symlink_rejected(self):
        (self.root / 'workspaces').rmdir()
        target = self.root / 'unrelated'
        target.mkdir()
        (self.root / 'workspaces').symlink_to(target, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.prepared()
        with self.assertRaises(ValueError):
            delete_workspace(self.root, target / 'anything')
        self.assertEqual(list(target.iterdir()), [])

    def test_no_hidden_material_in_any_git_object(self):
        for directory, data in discover(ROOT):
            _, repo, _ = prepare(self.root, directory, data, data['operations'][0])
            tracked = git(repo, 'ls-tree', '-r', '--name-only', 'HEAD')
            self.assertNotIn('evaluation', tracked)
            self.assertNotIn('setup.sh', tracked)
            self.assertNotIn('reference', git(repo, 'show-ref'))
            # Includes unreachable objects, not merely reachable history.
            objects = git(repo, 'cat-file', '--batch-all-objects', '--batch-check=%(objectname) %(objecttype)')
            blobs = [git(repo, 'cat-file', '-p', line.split()[0]) for line in objects.splitlines() if line.endswith(' blob')]
            for blob in blobs:
                self.assertNotIn('Preserve upstream behavior', blob)
                self.assertNotIn('schema_version', blob)
                self.assertNotIn('FILES', blob)
            evaluator = (directory / data['evaluation']['entrypoint']).read_text()
            self.assertNotIn(evaluator.strip(), blobs)
            if 'reference' in data['evaluation']:
                reference = (directory / data['evaluation']['reference']).read_text()
                self.assertNotIn(reference.strip(), blobs)
                combined_paths = {'007-c-inventory-api': 'inventory.c',
                                  '008-cpp-retry-budget': 'retry.cpp',
                                  '009-python-dirty-billing': 'invoice.py',
                                  '010-shell-deploy-config': 'config.sh',
                                  '011-javascript-batch-loader': 'loader.js',
                                  '012-typescript-profile-union': 'view.ts',
                                  '013-html-jinja-catalog': 'templates/products.html',
                                  '014-go-cursor-pagination': 'page.go',
                                  '015-java-route-boundary': 'Route.java',
                                  '016-php-namespaced-settings': 'settings.php',
                                  '017-csharp-utc-holidays': 'Schedule.cs'}
                if data['id'] in combined_paths:
                    name = combined_paths[data['id']]
                    contents = re.findall(r"cat > " + re.escape(name) + r" <<'SOURCE'\n(.*?)^SOURCE$", reference, re.M | re.S)
                    self.assertTrue(contents)
                    for content in contents:
                        self.assertNotIn(content.strip(), {b.strip() for b in blobs})
                else:
                    for embedded in re.findall(r'files = json.loads\((.*)\)', reference):
                        contents = json.loads(ast.literal_eval(embedded))
                        if 'app.py' in contents:
                            self.assertNotIn(contents['app.py'].strip(), blobs)
            self.assertEqual(git(repo, 'fsck', '--no-reflogs', '--unreachable'), '')

    def test_bundle_import(self):
        workspace, repo, initial = self.prepared()
        bundle = self.directory / 'repository.bundle'
        # Keep all test artifacts in the temporary tree.
        bundle = self.root / 'repository.bundle'
        git(repo, 'bundle', 'create', str(bundle), '--branches')
        data = copy.deepcopy(self.data)
        data['repository'] = {'type': 'bundle', 'bundle': bundle.name}
        _, imported, imported_state = prepare(self.root, self.root, data, self.op)
        self.assertEqual(initial['head'], imported_state['head'])
        self.assertEqual(initial['refs'], imported_state['refs'])
        self.assertEqual(git(imported, 'remote'), '')

    def test_campaign_matrix_repetitions_and_limit(self):
        definition = {'repetitions': 3, 'operations': ['merge', 'rebase']}
        expected = sum(len(data['operations']) for _, data in discover(ROOT)) * 3
        matrix = expand(ROOT, definition, {'name': 'a'}, expected).matrix
        self.assertEqual(len(matrix), expected)
        self.assertEqual({r['repetition'] for r in matrix}, {1, 2, 3})
        for maximum in [0, -1, 10]:
            with self.assertRaises(ValueError):
                expand(ROOT, definition, {'name': 'a'}, maximum)
        excessive = definition | {'repetitions': 10**12}
        with self.assertRaises(ValueError):
            expand(ROOT, excessive, {'name': 'a'}, 10)

    def test_result_persistence_no_overwrite(self):
        a, _, _ = self.prepared()
        b, _, _ = self.prepared()
        self.assertNotEqual(a, b)
        dump(a / 'record.json', {'status': 'PASS'})
        self.assertEqual(read(a / 'record.json'), {'status': 'PASS'})
        with self.assertRaises(FileExistsError):
            prepare(self.root, self.directory, self.data, self.op, a.name)

    def test_evaluation_contract(self):
        valid = {'schema_version': 1, 'checks': [{'id': 'behavior', 'category': 'functional', 'description': 'Behavior', 'status': 'PASS'}]}
        self.assertEqual(parse_checks(ROOT, json.dumps(valid)), valid['checks'])
        for invalid in ['not json', '{}', json.dumps({'schema_version': 1, 'checks': []})]:
            with self.assertRaises((ValueError, jsonschema.ValidationError)):
                parse_checks(ROOT, invalid)
        valid['checks'] *= 2
        with self.assertRaises(ValueError):
            parse_checks(ROOT, json.dumps(valid))

    def test_classifications(self):
        passed = {'checks': [{'category': 'git', 'status': 'PASS'}, {'category': 'functional', 'status': 'PASS'}]}
        self.assertEqual(classify({'exit_code': 0}, passed), 'SUCCESS')
        self.assertEqual(classify({'exit_code': 1}, passed), 'RESOLUTION_FAILED')
        self.assertEqual(classify({'exit_code': -9, 'timeout': True}, passed), 'TIMEOUT')
        self.assertEqual(classify({'exit_code': 125}, passed), 'INFRASTRUCTURE_ERROR')
        self.assertEqual(classify({'exit_code': 1, 'provider_error': True}, passed), 'PROVIDER_ERROR')
        self.assertEqual(classify({'exit_code': 0}, None), 'EVALUATION_ERROR')
        passed['checks'][1]['status'] = 'FAIL'
        self.assertEqual(classify({'exit_code': 0}, passed), 'FUNCTIONAL_FAILURE')
        passed['checks'][0]['status'] = 'FAIL'
        self.assertEqual(classify({'exit_code': 0}, passed), 'RESOLUTION_FAILED')
        passed['error'] = 'broken evaluator'
        self.assertEqual(classify({'exit_code': 0}, passed), 'EVALUATION_ERROR')

    def test_timeout_process_group(self):
        result = process(['sh', '-c', 'sleep 30 & wait'], timeout=0.1)
        self.assertTrue(result['timeout'])
        self.assertLess(result['duration'], 3)

    def test_credential_sanitization(self):
        secret = 'synthetic-credential-123'
        value = {'apiKey': secret, 'stdout': f'Bearer {secret} https://u:p@host/?token={secret}', 'nested': [secret]}
        output = json.dumps(redact(value, [secret]))
        self.assertNotIn(secret, output)
        self.assertNotIn('u:p', output)
        self.assertIn('[REDACTED]', output)

    def test_profiles_reject_credentials(self):
        profile = {'name': 'local', 'provider': 'ollama', 'model': 'qwen3:8b', 'executable': '/path', 'settings': {'apiKey': 'secret'}}
        path = self.root / 'profile.yaml'
        path.write_text(yaml.safe_dump({'profiles': [profile]}))
        with self.assertRaises(ValueError):
            profiles(ROOT, path)
        profile['settings'] = {}
        profile['endpoint'] = 'https://host?token=secret'
        path.write_text(yaml.safe_dump({'profiles': [profile]}))
        with self.assertRaises(ValueError):
            profiles(ROOT, path)

    def test_docker_mount_boundary(self):
        _, repo, _ = self.prepared()
        exe = self.root / 'git-ez'
        exe.write_text('#!/bin/sh\nexit 0\n')
        command = Docker().command('fixture', ['/opt/git-ez'], repo, [(exe, '/opt/git-ez', True)])
        mounts = [command[i+1] for i, value in enumerate(command) if value == '--mount']
        self.assertEqual(len(mounts), 2)
        self.assertIn('readonly', mounts[1])
        for forbidden in ['/var/run/docker.sock', str(ROOT / 'scenarios'), '/evaluation']:
            self.assertNotIn(forbidden, ' '.join(mounts))
        self.assertIn('--read-only', command)
        self.assertEqual(command[command.index('--network') + 1], 'none')

    def test_comparison_compatibility(self):
        a = {'initial': {'head': 'abc'}, 'scenario_fingerprint': 's', 'evaluation_fingerprint': 'e', 'profile': {'settings': {'seed': 1}}}
        b = copy.deepcopy(a)
        self.assertEqual(compatibility(a, b), [])
        b['evaluation_fingerprint'] = 'changed'
        b['profile']['settings']['seed'] = 2
        self.assertEqual(set(compatibility(a, b)), {'evaluation_fingerprint'})

    def test_report_denominators_include_missing(self):
        records = [{'status': 'SUCCESS'}, {'status': 'PROVIDER_ERROR'}, {'status': 'TIMEOUT'}]
        result = aggregate(records, 5)
        self.assertEqual(result['end_to_end_success']['denominator'], 5)
        self.assertEqual(result['missing'], 2)
        self.assertEqual(result['functional_success_among_evaluable']['denominator'], 0)

    def test_native_multiple_rebase_stops(self):
        from benchmark.qualification import integrate
        directory, data = scenario(ROOT, '006')
        _, repo, _ = prepare(self.root, directory, data, data['operations'][0])
        conflicted, stops = integrate(repo, data['operations'][0], 'reference', directory / data['evaluation']['reference'])
        self.assertTrue(conflicted)
        self.assertEqual(stops, 2)
        self.assertEqual(state(repo)['unfinished'], [])

    def test_nested_profile_credentials_and_unsafe_runtime_env(self):
        profile = {'name': 'local', 'provider': 'ollama', 'model': 'fixture', 'executable': '/path',
                   'settings': {'requestOptions': {'authorization': 'secret'}}}
        path = self.root / 'profile.yaml'
        for alteration in [{'settings': profile['settings']}, {'settings': {}, 'credential_env': 'GIT_CONFIG_COUNT'},
                           {'settings': {}, 'network': 'container:other'}]:
            candidate = profile | alteration
            path.write_text(yaml.safe_dump({'profiles': [candidate]}))
            with self.assertRaises(ValueError):
                profiles(ROOT, path)

    def test_explicit_host_network_in_profile(self):
        profile = {'name': 'local', 'provider': 'ollama', 'model': 'fixture',
                   'executable': '/path', 'network': 'host'}
        path = self.root / 'profile.yaml'
        path.write_text(yaml.safe_dump({'profiles': [profile]}))
        loaded = profiles(ROOT, path)['local']
        command = Docker().command('fixture', ['git', '--version'], self.root, network=loaded['network'])
        self.assertEqual(command[command.index('--network') + 1], 'host')

    def test_macos_binary_rejected(self):
        binary = self.root / 'git-ez'
        binary.write_bytes(b'\xcf\xfa\xed\xfe' + bytes(64))
        binary.chmod(0o755)
        with self.assertRaises(ValueError):
            binary_metadata(binary, 'arm64')

    def test_docker_timeout_force_cleanup(self):
        calls = []
        def fake(command, **kwargs):
            calls.append(command)
            return {'exit_code': -9, 'timeout': True, 'stdout': '', 'stderr': '', 'duration': 1}
        _, repo, _ = self.prepared()
        with patch('benchmark.execution.process', side_effect=fake):
            result = Docker().run(['sleep', '30'], repo, timeout=0.1)
        self.assertTrue(result['timeout'])
        self.assertTrue(any(call[:3] == ['docker', 'rm', '-f'] for call in calls))


@unittest.skipUnless(os.environ.get('BENCH_DOCKER_TESTS') == '1', 'set BENCH_DOCKER_TESTS=1 to run Docker integration')
class DockerIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='ez-tests-')
        self.root = Path(self.temporary.name)
        # Engine consumes schemas from a trusted root; resolution never receives it.
        shutil.copytree(ROOT / 'schemas', self.root / 'schemas')
        self.executable = self.root / 'git-ez-fixture'
        self.executable.write_text('''#!/bin/sh
set -eu
if [ "$1" = --version ]; then echo 'fixture 1.0'; exit 0; fi
[ ! -e /evaluation ]
[ ! -e /var/run/docker.sock ]
[ ! -e /scenarios ]
[ ! -e /results ]
[ ! -e /benchmark ]
[ ! -e /repository/setup.sh ]
[ ! -e /repository/evaluation ]
printf '%s\\n' "${BENCH_TEST_TOKEN:-}" >&2
mkdir -p .git/ez/audits/fixture
printf '%s\\n' "${BENCH_TEST_TOKEN:-}" > .git/ez/audits/fixture/trace.log
if git "$1" "$2"; then exit 0; fi
# Deterministic fixture for 002, with no mounted reference or hidden test access.
printf 'def greeting(name):\\n    return "Hi " + name.strip()\\n' > app.py
git add app.py
if [ "$1" = merge ]; then git commit --no-edit; else git rebase --continue; fi
''')
        self.executable.chmod(0o755)
        self.profile = {'name': 'fixture', 'executable': str(self.executable), 'provider': 'ollama', 'model': 'fixture', 'network': 'none'}

    def tearDown(self):
        result = self._outcome.result
        if any(test is self for test, _ in result.failures + result.errors):
            saved = ROOT / 'results' / identifier('test-failure')
            saved.parent.mkdir(exist_ok=True)
            shutil.copytree(self.root, saved, symlinks=True)
            print(f'Preserved failed test evidence: {saved}', flush=True)
        self.temporary.cleanup()

    @unittest.skipUnless(os.environ.get('BENCH_POLYGLOT_TESTS') == '1',
                         'set BENCH_POLYGLOT_TESTS=1 after building the optional image')
    def test_polyglot_resolution_cannot_read_hidden_assets(self):
        directory, data = scenario(ROOT, '013')
        _, repo, _ = prepare(self.root, directory, data, operation(data, 'merge'))
        probe = """from pathlib import Path
import jinja2
assert Path('/repository/templates/products.html').is_file()
for path in ['/evaluation', '/scenarios', '/results', '/benchmark',
             '/repository/evaluation', '/repository/setup.sh', '/var/run/docker.sock']:
    assert not Path(path).exists(), path
assert not any(p.name == 'reference.sh' for p in Path('/repository').rglob('*'))
"""
        result = Docker(data['environment']['image']).run(['python3', '-c', probe], repo)
        self.assertEqual(result['exit_code'], 0, result['stderr'])
        self.assertFalse(result['timeout'])

    def run_scenario(self, sid='002', op='merge', **kwargs):
        from benchmark.campaign import execute
        catalog = self.root / 'scenarios'
        if not catalog.exists():
            catalog.symlink_to(ROOT / 'scenarios', target_is_directory=True)
        definition = {'scenarios': {'ids': [sid]}, 'operations': [op], 'execution': kwargs}
        output = execute(self.root, expand(self.root, definition, self.profile))
        return output / read(output / 'campaign.json')['runs'][0]['path']

    def test_full_resolution_reevaluation_and_sanitization(self):
        from benchmark.evaluation import evaluate
        from benchmark.reporting import report
        self.profile['credential_env'] = 'BENCH_TEST_TOKEN'
        with patch.dict(os.environ, {'BENCH_TEST_TOKEN': 'synthetic-secret-not-a-real-token'}):
            output = self.run_scenario()
        metadata = read(output / 'metadata.json')
        jsonschema.validate(metadata, read(ROOT / 'schemas/result.schema.json'))
        result = report(self.root, output)
        self.assertEqual(result['summary']['outcomes']['SUCCESS'], 1, result)
        original = fingerprint(output / 'repository')
        directory, data = scenario(ROOT, '002')
        evaluation = evaluate(self.root, output, directory, data)
        self.assertEqual(evaluation['status'], 'SUCCESS', evaluation)
        self.assertEqual(len(list((output / 'evaluations').iterdir())), 2)
        self.assertEqual(original, fingerprint(output / 'repository'))
        for path in output.rglob('*'):
            if path.is_file():
                self.assertNotIn(b'synthetic-secret-not-a-real-token', path.read_bytes(), str(path))
        self.assertTrue((output / 'journals/ez/audits/fixture/trace.log').exists())

    def test_clean_control_and_rebase(self):
        from benchmark.reporting import report
        for sid, op in [('001', 'merge'), *[('002', 'rebase')] * 5]:
            output = self.run_scenario(sid, op)
            self.assertEqual(report(self.root, output)['summary']['outcomes']['SUCCESS'], 1,
                             json.dumps(report(self.root, output)) + ((output / 'error.json').read_text() if (output / 'error.json').exists() else ''))

    def test_failed_resolution_preserved_and_evaluated(self):
        self.executable.write_text('#!/bin/sh\nif [ "$1" = --version ]; then echo fixture; exit 0; fi\ngit "$1" "$2"\n')
        for op in ['merge', 'rebase']:
            output = self.run_scenario(op=op)
            self.assertTrue((output / 'repository/.git').exists())
            latest = read(output / 'latest-evaluation.json')
            self.assertEqual(latest['status'], 'RESOLUTION_FAILED', read(output / 'metadata.json'))

    def test_real_docker_timeout_removed(self):
        self.executable.write_text('#!/bin/sh\nif [ "$1" = --version ]; then echo fixture; exit 0; fi\nsleep 60\n')
        output = self.run_scenario(timeout=1)
        self.assertTrue(read(output / 'resolution.json')['timeout'])
        self.assertEqual(read(output / 'latest-evaluation.json')['status'], 'TIMEOUT')
        containers = process(['docker', 'ps', '--filter', 'name=ez-bench-', '--format', '{{.Names}}'])
        self.assertEqual(containers['stdout'].strip(), '')

    def test_campaign_execution_reporting_and_comparison(self):
        from benchmark.campaign import execute
        from benchmark.reporting import compare, report
        # Only the discovery engine sees this trusted source link; Docker never mounts it.
        (self.root / 'scenarios').symlink_to(ROOT / 'scenarios', target_is_directory=True)
        definition = {'schema_version': 2, 'name': 'fixture-campaign',
                      'scenarios': {'ids': ['001-clean-integration']}, 'operations': ['merge'],
                      'repetitions': 2}
        plan = expand(self.root, definition, self.profile)
        first = execute(self.root, plan)
        self.assertFalse(read(first / 'campaign.json')['comparative'])
        document = report(self.root, first, 'model')
        self.assertEqual(document['summary']['planned'], 2)
        self.assertEqual(document['summary']['outcomes']['SUCCESS'], 2)
        second = execute(self.root, plan)
        comparison = compare(self.root, first, second)
        self.assertTrue(comparison['compatible'], comparison)
        # Mark a campaign slot missing and ensure it remains in the denominator.
        original = read(second / 'campaign.json')
        original['runs'].pop()
        dump(second / 'campaign.json', original)
        incomplete = report(self.root, second, 'difficulty')
        self.assertEqual(incomplete['summary']['missing'], 1)
        self.assertEqual(incomplete['summary']['end_to_end_success']['denominator'], 2)
        self.assertFalse(compare(self.root, first, second)['compatible'])

    def test_secret_in_git_object_withholds_repository(self):
        self.profile['credential_env'] = 'BENCH_TEST_TOKEN'
        self.executable.write_text('''#!/bin/sh
if [ "$1" = --version ]; then echo fixture; exit 0; fi
git "$1" "$2"
printf '%s' "$BENCH_TEST_TOKEN" > leaked.txt
git add leaked.txt
git commit -qm leak
rm leaked.txt
''')
        with patch.dict(os.environ, {'BENCH_TEST_TOKEN': 'synthetic-object-secret'}):
            output = self.run_scenario('001')
        self.assertEqual(read(output / 'metadata.json')['status'], 'INFRASTRUCTURE_ERROR')
        self.assertFalse((output / 'repository').exists())
        for path in output.rglob('*'):
            if path.is_file():
                self.assertNotIn(b'synthetic-object-secret', path.read_bytes())

    def test_audit_collection_failure_does_not_change_success(self):
        from benchmark.reporting import report
        with patch('benchmark.audit.collect', side_effect=OSError('untrusted error text')):
            output = self.run_scenario('001')
        result = report(self.root, output)
        self.assertEqual(result['summary']['outcomes']['SUCCESS'], 1, result)
        self.assertEqual(result['run']['resolution']['audit']['state'], 'collection_error')
        self.assertTrue((output / 'repository/.git').is_dir())
        self.assertNotIn('untrusted error text', json.dumps(result))

    def test_evaluator_has_no_credentials_and_readonly_tests(self):
        directory, data = scenario(ROOT, '001')
        _, repo, _ = prepare(self.root, directory, data, data['operations'][0])
        docker = Docker()
        result = docker.run(['sh', '-c', 'test -z "${BENCH_TEST_TOKEN:-}" && ! touch /evaluation/new-file && echo isolated'],
                            repo, [(directory / 'evaluation', '/evaluation', True)])
        self.assertEqual(result['exit_code'], 0)
        self.assertIn('isolated', result['stdout'])


class ResolutionCommandTests(unittest.TestCase):
    def test_automatic_mode_and_single_shell_check(self):
        import shlex
        from benchmark.execution import resolution_command

        operation = {'type': 'rebase', 'target': 'topic'}
        base = ['/opt/git-ez', 'rebase', 'topic', '--assume-yes']
        self.assertEqual(resolution_command(operation, []), base)
        check = ['python3', 'check with spaces.py', "quote' and $HOME", ';', '']
        command = resolution_command(operation, check)
        self.assertEqual(command[:-1], base + ['--check'])
        self.assertEqual(shlex.split(command[-1]), check)

if __name__ == '__main__':
    unittest.main()
