"""Catalog filters must agree across listing and campaign planning."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from benchmark.cli import main
from benchmark.scenarios import behavior, discover, load, resolve_id, select

ROOT = Path(__file__).resolve().parents[1]


class SelectionTests(unittest.TestCase):
    def test_catalog(self):
        cases = select(ROOT)
        expected = [(data['id'], op['id']) for _, data in discover(ROOT) for op in data['operations']]
        self.assertEqual([(data['id'], op['id']) for _, data, op in cases], expected)
        self.assertEqual({behavior(data) for _, data, _ in cases}, {'clean', 'resolution', 'arbitration'})

    def test_single_operation_id_is_distinct_from_git_type(self):
        data = {'operations': [{'id': 'first', 'type': 'merge'}, {'id': 'second', 'type': 'merge'}]}
        with patch('benchmark.scenarios.discover', return_value=[(ROOT, data)]):
            self.assertEqual(len(select(ROOT, {'operations': ['merge']})), 2)
            self.assertEqual(select(ROOT, {'operation_id': 'second'})[0][2]['id'], 'second')

    def test_intersection(self):
        definition = load(ROOT, ROOT / 'campaigns/rc-qualification.yaml', 'campaign')
        criteria = dict(definition['scenarios'], operations=definition['operations'])
        cases = select(ROOT, criteria, {'operations': ['rebase']})
        self.assertEqual([data['id'][:3] for _, data, _ in cases], ['001', '002', '005', '006'])
        self.assertTrue(all(op['type'] == 'rebase' for _, _, op in cases))

    def test_tags_and_ids_do_not_duplicate_operations(self):
        cases = select(ROOT, {'tags': ['human-arbitration', 'synthetic'], 'difficulty': [2],
                              'ids': ['018', '018', '019'], 'language': 'python'},
                       {'behavior': 'arbitration', 'tags': ['human-arbitration']})
        self.assertEqual([data['id'][:3] for _, data, _ in cases], ['018', '019'])

    def test_reject_invalid_selection(self):
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            resolve_id([Path('001-a/scenario.yaml'), Path('001-b/scenario.yaml')], '001')
        with self.assertRaisesRegex(ValueError, 'Unknown'):
            select(ROOT, {'ids': ['001', 'missing']})
        with self.assertRaisesRegex(ValueError, 'no operations'):
            select(ROOT, {'operations': ['merge']}, {'operations': ['rebase']})


class LaunchTests(unittest.TestCase):
    def preview(self, *args, status=0):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err), patch('benchmark.campaign.preflight') as prepare:
            code = main(['run', '--profile', 'local-qwen', '--profiles', str(ROOT / 'profiles.example.yaml'),
                         '--dry-run', *args])
        prepare.assert_not_called()
        self.assertEqual(code, status, err.getvalue())
        if status:
            self.assertTrue(err.getvalue())
            return
        return json.loads(out.getvalue().split('\n', 1)[1])

    def test_equivalent_selection_paths(self):
        single = self.preview('003')
        self.assertEqual(single, self.preview('--id', '003', '--operation', 'merge'))
        self.assertEqual(single, self.preview('--campaign', str(ROOT / 'campaigns/audit-smoke.yaml')))
        self.assertEqual(single[0]['profile'], 'local-qwen')

    def test_narrow_campaign_before_applying_limit(self):
        args = ['--campaign', str(ROOT / 'campaigns/rc-qualification.yaml'), '--max-executions', '4']
        self.preview(*args, status=2)
        self.assertEqual(len(self.preview(*args, '--operation', 'rebase')), 4)
        self.preview(*args, '--tag', 'human-arbitration', status=2)

    def test_explicit_launch_required(self):
        self.preview(status=2)
        self.preview('--language', '', '--difficulty', '2', status=2)
        self.preview('004', '--operation', 'merge', '--operation', 'rebase', status=2)
        self.preview('001', '--profile', 'remote-model-a', status=2)

    def test_campaign_exit_status(self):
        for successes, expected in [(1, 0), (0, 1)]:
            summary = {'summary': {'success': successes}}
            with patch('benchmark.campaign.execute', return_value=ROOT), \
                 patch('benchmark.cli.read', return_value=summary), \
                 patch('benchmark.views.terminal', return_value='summary'), redirect_stdout(StringIO()):
                code = main(['run', '001', '--profile', 'local-qwen',
                             '--profiles', str(ROOT / 'profiles.example.yaml')])
                self.assertEqual(code, expected)

    def test_bad_last_reference_prevents_all_resolution(self):
        from benchmark.campaign import execute, expand
        plan = expand(ROOT, {'operations': ['merge']}, {'name': 'fixture', 'provider': 'openai', 'model': 'mock'}, filters={'ids': ['018', '019']})
        image = {'id': 'fixture', 'architecture': 'arm64', 'os': 'linux'}
        version = {'exit_code': 0, 'timeout': False, 'stdout': 'git version fixture'}
        with patch('benchmark.execution.Docker.inspect', return_value=image), \
             patch('benchmark.execution.Docker.run', return_value=version), \
             patch('benchmark.workspace.prepare', side_effect=[(None, None, {}), ValueError('bad ref')]), \
             patch('benchmark.workspace.delete_workspace'), patch('benchmark.campaign.run') as resolve:
            with self.assertRaisesRegex(ValueError, 'bad ref'):
                import tempfile
                with tempfile.TemporaryDirectory() as tmp:
                    execute(Path(tmp), plan)
            resolve.assert_not_called()
