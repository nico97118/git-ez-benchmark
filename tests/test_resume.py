"""Only untouched slots may start again, even after a hard interruption."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from benchmark.campaign import execute, expand, resume
from benchmark.cli import main
from benchmark.common import dump, fingerprint
from benchmark.report import finish, load_report, new_report, pin, save
from benchmark.storage import exclusive

ROOT = Path(__file__).resolve().parents[1]


class ResumeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / 'schemas').symlink_to(ROOT / 'schemas')
        first = Path('scenarios/001-clean-integration')
        shutil.copytree(ROOT / first, self.root / first)
        self.profile = {'name': 'demo', 'provider': 'openai', 'model': 'fixture', 'executable': '/fixture'}
        self.file = self.root / 'custom.yaml'
        dump(self.file, {'profiles': [self.profile]})
        self.output = self.root / 'results/run-test'
        self.path = self.output / 'report.json'
        self.plan = expand(self.root, {'execution': {'timeout': 17}}, self.profile)
        self.context = {'binary': {'sha256': 'original'}, 'execution_contract': 4,
                        'evaluation_revision': 'rev', 'evaluation_contract': 'contract',
                        'cases': [{'scenario': data['id'], 'operation': op, 'initial': {}, 'problem_digest': 'a'*64, 'functional_digest': 'b'*64,
                                   'limits': {'check': [], 'resolution_timeout': 17},
                                   'resolution_image': {}, 'evaluation_image': {},
                                   'scenario_fingerprint': fingerprint(directory), 'evaluation_fingerprint': 'tests'}
                                  for directory, data, op in self.plan.cases]}
        self.prepare = self.enterContext(patch('benchmark.campaign.preflight', return_value=self.context))
        self.run = self.enterContext(patch('benchmark.campaign.run', return_value={'status': 'SUCCESS'}))
        self.enterContext(redirect_stdout(StringIO()))
        self.snapshot(self.plan)

    def snapshot(self, plan):
        self.doc = new_report(self.output.name, plan)
        pin(self.doc, self.context)
        save(self.output, self.doc)

    def resume(self):
        return resume(self.root, self.output.name, self.file)

    def test_exact_remaining_calls_and_original_denominator(self):
        plan = expand(self.root, {'repetitions': 50, 'execution': {'timeout': 17}},
                      self.profile)
        self.snapshot(plan)
        rows = self.doc['cases']
        for i, row in enumerate(rows[:63]):
            finish(row, {'status': 'SUCCESS' if i < 58 else 'TIMEOUT'})
        rows[63]['state'] = 'running'
        save(self.output, self.doc)
        self.assertEqual(main(['--root', str(self.root), 'resume', self.output.name,
                               '--profiles', str(self.file)]), 1)
        self.assertEqual(self.prepare.call_args.args[-1], 17)
        self.assertEqual([call.kwargs['output'].name for call in self.run.call_args_list],
                         [r['id'] for r in rows[64:]])
        result = load_report(self.path)
        self.assertEqual(result['cases'][:63], rows[:63])
        self.assertEqual(result['cases'][63]['state'], 'interrupted')
        self.assertEqual(result['summary']['completed'], 99)
        self.assertEqual(result['summary']['outcomes'], {'SUCCESS': 94, 'TIMEOUT': 5})
        self.assertIn('interrupted', self.path.with_suffix('.html').read_text())
        with self.assertRaisesRegex(ValueError, 'No pending'):
            self.resume()
        self.assertEqual(self.run.call_count, 36)

    def test_interruption_after_call_before_finish_and_exclusion(self):
        def resolve(*args, **kwargs):
            with self.assertRaisesRegex(ValueError, 'already active'):
                resume(self.root, kwargs['campaign'], self.file)
            return {'status': 'SUCCESS'}

        self.run.side_effect = resolve
        with patch('benchmark.campaign.finish', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                execute(self.root, self.plan)
        name = self.run.call_args.kwargs['campaign']
        output = resume(self.root, name, self.file)
        self.assertEqual([r['state'] for r in load_report(output / 'report.json')['cases']],
                         ['interrupted', 'completed'])
        self.assertEqual(self.run.call_count, 2)

    def test_before_first_call_and_independent_lock(self):
        with exclusive(self.output):
            with self.assertRaisesRegex(ValueError, 'already active'):
                self.resume()
        self.run.assert_not_called()
        extra = Path('scenarios/002-textual-modification')
        shutil.copytree(ROOT / extra, self.root / extra)
        self.resume()
        self.assertEqual(self.run.call_count, 2)

    def test_concurrent_resume_cannot_start_a_second_call(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        active, release = Event(), Event()

        def resolve(*args, **kwargs):
            active.set()
            self.assertTrue(release.wait(10))
            return {'status': 'SUCCESS'}

        self.run.side_effect = resolve
        with ThreadPoolExecutor(1) as pool:
            job = pool.submit(self.resume)
            try:
                self.assertTrue(active.wait(10))
                with self.assertRaisesRegex(ValueError, 'already active'):
                    self.resume()
            finally:
                release.set()
            job.result()
        self.assertEqual(self.run.call_count, 2)

    def test_unpinned_report_cannot_be_resumed(self):
        save(self.output, new_report(self.output.name, self.plan))
        with self.assertRaisesRegex(ValueError, 'preflight'):
            self.resume()
        self.prepare.assert_not_called()
        self.run.assert_not_called()

    def test_last_running_case_needs_no_provider(self):
        first, last = self.doc['cases']
        finish(first, {'status': 'SUCCESS'})
        last['state'] = 'running'
        save(self.output, self.doc)
        resume(self.root, self.output.name)
        self.assertEqual(load_report(self.path)['cases'][-1]['state'], 'interrupted')
        self.prepare.assert_not_called()
        self.run.assert_not_called()

    def test_drift_anywhere_blocks_every_call(self):
        original = self.path.read_bytes()
        for obj, key in [(self.context, 'binary'), (self.context, 'evaluation_revision'),
                         (self.context['cases'][-1], 'evaluation_fingerprint'),
                         (self.context['cases'][-1], 'resolution_image'),
                         (self.context['cases'][-1], 'initial')]:
            with self.subTest(key=key), patch.dict(obj, {key: 'changed'}):
                with self.assertRaisesRegex(ValueError, key):
                    self.resume()
        dump(self.file, {'profiles': [self.profile | {'settings': {'agentMaxTurns': 12}}]})
        with self.assertRaisesRegex(ValueError, 'profile_digest'):
            self.resume()
        self.assertEqual(self.path.read_bytes(), original)
        self.run.assert_not_called()

    def test_changed_setup_blocks_preparation(self):
        directory, data, _ = self.plan.cases[0]
        (directory / data['repository']['setup']).write_text('exit 1')
        with self.assertRaisesRegex(ValueError, 'scenario or tests'):
            self.resume()
        self.prepare.assert_not_called()
        self.run.assert_not_called()

    def test_pending_evidence_and_changed_selection_are_refused(self):
        (self.output / 'artifacts/case-00002').mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'evidence'):
            self.resume()
        self.doc['cases'].pop()
        save(self.output, self.doc)
        with self.assertRaisesRegex(ValueError, 'selection_digest'):
            self.resume()
        self.run.assert_not_called()
