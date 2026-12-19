"""Public results are portable and independent of private evidence."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmark.campaign import expand
from benchmark.report import finish, load_report, new_report, save
from benchmark.views import render
from test_audit import resolution, example

ROOT = Path(__file__).resolve().parents[1]
PROFILE = {'name': 'demo', 'provider': 'openai', 'model': '<script>bad()</script>',
           'executable': '/private/binary', 'settings': {'prompt': 'private note'}}


class ReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'report.json'

    def test_portable_diagnostics(self):
        doc = new_report('demo', expand(ROOT, {}, PROFILE, filters={'ids': ['001', '010', '018']}))
        for row in doc['cases']:
            fail = row['scenario'].startswith('010-') and row['operation'] == 'merge'
            semantic = {'resolution': 'true_resolution', 'arbitration': 'true_abstention',
                        'clean': None}[row['expected']]
            checks = [{'id': key, 'category': 'git', 'status': 'FAIL', 'diagnostic': 'private note'}
                      for key in ('index', 'operation')] if fail else []
            finish(row, {'status': 'RESOLUTION_FAILED' if fail else 'SUCCESS',
                         'semantic_outcome': 'false_abstention' if fail else semantic,
                         'evaluation': {'checks': checks}})
        save(self.path.parent, doc)
        summary = load_report(self.path)['summary']
        self.assertEqual(summary['issues'], {'false_abstention': 1})
        self.assertEqual(summary['success'], 4)
        self.assertEqual(summary['behaviors']['resolution'], {'success': 1, 'planned': 2})
        page = render(self.path).read_text()
        self.assertIn('false_abstention', page)
        self.assertNotIn('<script>', page)
        self.assertNotIn('private note', self.path.read_text())
        self.assertNotIn('/private/binary', self.path.read_text())

    def test_saved_unknown_failure_is_refined_using_original_limits(self):
        summary = example('resolution-failure')
        summary['outcome']['failure'].update(category='unknown', code='unknown')
        summary['llm']['failed_model_calls'] = 1
        saved = resolution(summary, code=1, failure_origin='unknown')
        row = {'limits': {'agent': {'agentMaxTurns': 1}}}
        finish(row, {'status': 'RESOLUTION_FAILED', 'resolution': saved})
        self.assertEqual(row['reason'], 'probable_model_budget_exhaustion')
        self.assertEqual(row['status'], 'RESOLUTION_FAILED')
        self.assertEqual(saved['failure_origin'], 'unknown')

    def test_technical_verdict_takes_precedence_over_audit_origin(self):
        doc = new_report('demo', expand(ROOT, {}, PROFILE, filters={'ids': ['001']}))
        for row, status in zip(doc['cases'], ['TIMEOUT', 'INFRASTRUCTURE_ERROR'], strict=True):
            finish(row, {'status': status, 'resolution': {'failure_origin': 'unknown'}})
        save(self.path.parent, doc)
        self.assertEqual(load_report(self.path)['summary']['issues'], {'TIMEOUT': 1, 'INFRASTRUCTURE_ERROR': 1})

    def test_invalid_metric_is_rejected_before_aggregation(self):
        import jsonschema
        from benchmark.common import dump
        doc = new_report('demo', expand(ROOT, {}, PROFILE, filters={'ids': ['001']}))
        finish(doc['cases'][0], {'status': 'SUCCESS'})
        save(self.path.parent, doc)
        doc['cases'][0]['metrics']['wall_seconds']['status'] = 'complete'
        dump(self.path, doc)
        with self.assertRaises(jsonschema.ValidationError):
            load_report(self.path)

    def test_missing_is_not_zero(self):
        doc = new_report('demo', expand(ROOT, {}, PROFILE, filters={'ids': ['001']}))
        finish(doc['cases'][0], {'status': 'SUCCESS', 'resolution': resolution(example('native-success'))})
        save(self.path.parent, doc)
        self.assertEqual(doc['summary']['completed'], 1)
        self.assertEqual(doc['cases'][0]['metrics']['llm.model_calls']['value'], 0)
        self.assertIn('pending', render(self.path).read_text())


    def test_partial_report_survives_replace_failure(self):
        doc = new_report('demo', expand(ROOT, {}, PROFILE, filters={'ids': ['001']}))
        save(self.path.parent, doc)
        doc['cases'][0]['state'] = 'running'
        with patch.object(Path, 'replace', side_effect=OSError('interrupted')):
            with self.assertRaises(OSError):
                save(self.path.parent, doc)
        self.assertEqual(load_report(self.path)['cases'][0]['state'], 'pending')

    def test_parallel_runs_and_interruption(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from benchmark.campaign import execute
        root = self.path.parent
        archive = root / 'results/corpus-old/report.json'
        archive.parent.mkdir(parents=True)
        archive.write_text('leave intact')
        plan = expand(ROOT, {}, PROFILE, filters={'ids': ['001']})
        barrier = Barrier(2)

        def resolve(*args, **kwargs):
            if kwargs['output'].name == 'case-00001' and barrier.wait(timeout=10) == 0:
                raise KeyboardInterrupt
            return {'status': 'SUCCESS'}

        context = {'binary': {}, 'execution_contract': 4, 'evaluation_revision': 'rev',
                   'evaluation_contract': 'contract', 'cases': [
                       {'scenario': data['id'], 'operation': op, 'initial': {}, 'problem_digest': 'a'*64, 'functional_digest': 'b'*64,
                        'limits': {'check': []}, 'resolution_image': {}, 'evaluation_image': {},
                        'scenario_fingerprint': 'scenario', 'evaluation_fingerprint': 'tests'}
                       for _, data, op in plan.cases]}
        with patch('benchmark.campaign.preflight', return_value=context), \
             patch('benchmark.campaign.run', side_effect=resolve), ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(execute, root, plan) for _ in range(2)]
            self.assertEqual(sum(isinstance(job.exception(), KeyboardInterrupt) for job in jobs), 1)
        reports = [load_report(path) for path in root.glob('results/run-*/report.json')]
        self.assertEqual(sorted([r['state'] for r in d['cases']] for d in reports),
                         [['completed', 'completed'], ['interrupted', 'pending']])
        self.assertEqual(archive.read_text(), 'leave intact')

    def test_reassessment_preserves_source_and_missing_evidence(self):
        from benchmark.common import dump, fingerprint
        from benchmark.reevaluation import reevaluate
        root = self.path.parent
        (root / 'scenarios').symlink_to(ROOT / 'scenarios')
        (root / 'schemas').symlink_to(ROOT / 'schemas')
        source = root / 'results/run-original'
        plan = expand(ROOT, {}, PROFILE, filters={'ids': ['001']})
        doc = new_report(source.name, plan)
        for row in doc['cases']:
            row.update(difficulty=5, language='old', tags=['obsolete'], limits={}, problem_digest='a'*64, functional_digest='b'*64)
            finish(row, {'status': 'FUNCTIONAL_FAILURE', 'resolution': {'duration': 2.5}})
        save(source, doc)
        _, data, op = plan.cases[0]
        evidence = source / 'artifacts/case-00001'
        (evidence / 'repository').mkdir(parents=True)
        dump(evidence / 'metadata.json', {'id': evidence.name, 'operation': op, 'campaign': source.name,
             'scenario': data, 'initial': {}, 'profile': PROFILE, 'scenario_fingerprint': 'original',
             'resolution': {'exit_code': 0}})
        dump(evidence / 'resolution.json', {'exit_code': 0, 'duration': 2.5})
        original = fingerprint(source)
        evaluation = {'environment': {'id': 'image'}, 'evaluation_fingerprint': 'new',
                      'checks': [{'id': 'test', 'category': 'functional', 'status': 'PASS'}]}
        with patch('benchmark.evaluation.evaluate_copy', return_value=evaluation) as evaluate, \
             patch('benchmark.execution.run') as resolve:
            result = load_report(reevaluate(root, source) / 'report.json')
            resolve.assert_not_called()
            self.assertIsNone(evaluate.call_args.args[-1])
        self.assertEqual(fingerprint(source), original)
        self.assertIn('Previous', (source.parent / result['id'] / 'report.html').read_text())
        self.assertEqual(result['source'], source.name)
        first, missing = result['cases']
        for row in (first, missing):
            self.assertEqual((row['difficulty'], row['language'], row['tags']),
                             (data['difficulty'], data['language'], data['tags']))
        self.assertEqual((first['previous_status'], first['status']), ('FUNCTIONAL_FAILURE', 'SUCCESS'))
        self.assertEqual(first['metrics']['wall_seconds']['value'], 2.5)
        self.assertEqual(first['evaluation_fingerprint'], 'new')
        self.assertEqual(first['problem_digest'], 'a'*64)
        self.assertNotEqual(first['functional_digest'], 'b'*64)
        self.assertEqual(missing['state'], 'unavailable')
        self.assertNotIn('status', missing)

    def test_functional_identity_tracks_inputs_not_catalog_labels(self):
        from benchmark.contracts import functional_digest, problem_digest
        _, data, op = expand(ROOT, {}, PROFILE, filters={'ids': ['001']}).cases[0]
        state = {'head': 'abcd', 'git_version': 'one'}
        problem = problem_digest(state, op, data)
        self.assertEqual(problem, problem_digest(dict(state, git_version='two'), op, dict(data, difficulty=5)))
        self.assertNotEqual(problem, problem_digest(state, dict(op, target='other'), data))
        self.assertNotEqual(problem, problem_digest(state, op, dict(data, expectations={})))
        self.assertNotEqual(problem, problem_digest(dict(state, head='other'), op, data))

        def identity(scenario=data, tests='tests'):
            return functional_digest(problem, scenario, tests, {'id': 'image'}, 'revision')

        self.assertEqual(identity(), identity(dict(data, description='new', timeouts={'resolution': 1})))
        self.assertNotEqual(identity(), identity(tests='changed'))
        self.assertNotEqual(identity(), identity(dict(data, evaluation={'entrypoint': 'other'})))
        self.assertNotEqual(identity(), identity(dict(data, timeouts={'evaluation': 1})))
