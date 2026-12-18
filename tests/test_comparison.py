"""Portable comparisons require neither the catalog nor private evidence."""
from pathlib import Path
import tempfile
import unittest

from benchmark.campaign import expand
from benchmark.common import dump
from benchmark.compatibility import scope
from benchmark.report import finish, new_report, save
from test_report import PROFILE, ROOT


def fixture(name, plan):
    doc = new_report(name, plan)
    doc['binary'] = {'sha256': name}
    for row in doc['cases']:
        row.update(problem_digest='a'*64, functional_digest='b'*64,
                   evaluation_image={'id': 'image'}, resolution_image={'id': 'base'},
                   limits={}, check_digest=None)
        finish(row, {'status': 'SUCCESS', 'resolution': {'duration': 2}})
    return doc


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        plan = expand(ROOT, {}, PROFILE, filters={'ids': ['001']})
        self.docs = [fixture('run-' + name, plan) for name in 'abc']
        self.paths = [self.root / doc['id'] / 'report.json' for doc in self.docs]

    def write(self):
        for doc, path in zip(self.docs, self.paths):
            save(path.parent, doc)
        return self.paths

    def test_global_intersection_and_latest_labels(self):
        self.docs[0]['cases'].pop()
        self.docs[2]['cases'][0]['difficulty'] = 5
        self.docs[2].update(kind='reevaluation', source='run-original', created='2030-01-01T00:00:00Z')
        finish(self.docs[1]['cases'][0], {'status': 'TIMEOUT'})
        paths = self.write()
        for order in (paths, paths[::-1]):
            result = scope(order)
            self.assertEqual(len(result['operations']), 1)
            self.assertEqual(result['operations'][0]['difficulty'], 5)
            self.assertEqual(result['operations'][0]['reclassified'], ['difficulty'])
            self.assertIn('absent', result['excluded'][0]['reasons'])
            self.assertIn('binary', result['differences'])

    def test_empty_intersection_explains_every_exclusion(self):
        self.docs[0]['cases'][0]['functional_digest'] = 'f'*64
        self.docs[1]['cases'][1].update(state='interrupted')
        self.docs[1]['cases'][1].pop('status')
        with self.assertRaisesRegex(ValueError, 'different functional identity') as caught:
            scope(self.write())
        self.assertIn('no completed result', str(caught.exception))

    def test_duplicate_sources_and_old_schema(self):
        self.docs[2].update(kind='reevaluation', source='run-a')
        with self.assertRaisesRegex(ValueError, 'Duplicate launch'):
            scope(self.write())
        self.docs[0].update(kind='reevaluation', source='run-a')
        with self.assertRaisesRegex(ValueError, 'Duplicate launch'):
            scope(self.write())
        dump(self.paths[0], {'schema_version': 1})
        with self.assertRaisesRegex(ValueError, 'schema 2'):
            scope(self.paths)

    def test_preflight_required(self):
        self.docs[0].pop('binary')
        with self.assertRaisesRegex(ValueError, 'preparation'):
            scope(self.write())

    def test_equal_weights_and_missing_usage(self):
        from benchmark.comparison import compare
        from benchmark.metrics import metric
        rows = self.docs[0]['cases']
        for n in range(2, 6):
            row = dict(rows[1], repetition=n, id=f'case-{n+1}')
            finish(row, {'status': 'SUCCESS' if n == 2 else 'TIMEOUT', 'resolution': {'duration': 10}})
            rows.append(row)
        rows[0]['metrics']['input_tokens'] = metric('partial', 9)
        result = compare(self.write())
        first = result['summary'][0]
        self.assertAlmostEqual(first['rate'], .7)
        self.assertEqual((first['completed'], first['success']), (6, 3))
        seconds = first['usage']['wall_seconds']
        self.assertEqual(seconds['total'], 44)
        self.assertEqual(seconds['efficiency']['mean'], 4)
        self.assertIsNone(first['usage']['input_tokens']['efficiency'])
        self.assertEqual(first['usage']['input_tokens']['partial'], 9)
        self.assertEqual(result['divergent'], 1)
        self.assertEqual(result['common_success'], 2)

    def test_skipped_and_errored_checks_remain_distinct(self):
        from benchmark.comparison import divergences, observations

        def sample(key, status):
            row = self.docs[0]['cases'][0].copy()
            checks = [dict(id=key, category='functional', status=status),
                      dict(id='optional', category='functional', status='FAIL', mandatory=False)]
            finish(row, dict(status='EVALUATION_ERROR', evaluation=dict(checks=checks)))
            return observations([row])

        skipped = sample('stubs', 'SKIPPED')
        self.assertEqual(skipped['diagnostics']['EVALUATION_ERROR'], {'functional / stubs / SKIPPED': 1})
        for other in (sample('exports', 'SKIPPED'), sample('stubs', 'ERROR')):
            self.assertEqual(list(divergences([skipped, other])), ['diagnostic'])

    def test_diagnostics_conditioned_on_failure_kind(self):
        from benchmark.comparison import divergences, observations
        row = self.docs[0]['cases'][0]

        def failure(key):
            check = {'category': 'functional', 'status': 'FAIL', 'id': key}
            result = row.copy()
            finish(result, {'status': 'FUNCTIONAL_FAILURE', 'evaluation': {'checks': [check, check]}})
            return result

        a, b = failure('alpha'), failure('beta')
        left = observations([a, a])
        self.assertEqual(left['diagnostics']['FUNCTIONAL_FAILURE']['functional / alpha / FAIL'], 2)
        self.assertEqual(list(divergences([left, observations([a]*6)])), [])
        self.assertEqual(list(divergences([left, observations([a, b])])), ['diagnostic'])
        self.assertEqual(list(divergences([left, observations([row])])), ['result', 'behavior'])
        self.assertEqual(list(divergences([left, observations([row, b])])),
                         ['result', 'behavior', 'diagnostic'])

    def test_json_from_paths_and_local_ids(self):
        import json
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from benchmark.cli import main
        paths = self.write()
        (self.root / 'results').mkdir()
        paths[0].parent.rename(self.root / 'results/run-a')
        args = ['--root', str(self.root), 'compare', '--json', 'run-a']
        output, error = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            self.assertEqual(main(args + [str(paths[1])]), 0)
            self.assertEqual(error.getvalue(), '')
            self.assertEqual(main(args + ['run-a']), 2)
        self.assertIn('Duplicate launch', error.getvalue())
        self.assertNotIn('private note', output.getvalue())
        self.assertEqual(len(json.loads(output.getvalue())['operations']), 2)
        self.assertFalse(list(self.root.rglob('*.html')))

    def test_offline_file_from_another_directory_and_safe_replacement(self):
        import json
        import subprocess
        paths = self.write()
        original = paths[0].read_bytes()
        alias = self.root / 'alias'
        alias.hardlink_to(paths[0])

        def invoke(*args, expected=0):
            command = [ROOT / 'bench', 'compare', *(p.relative_to(self.root) for p in paths), *args]
            result = subprocess.run(command, cwd=self.root, text=True, capture_output=True)
            self.assertEqual(result.returncode, expected, result.stderr)
            return result.stdout

        invoke()
        page = self.root / 'comparison.html'
        html = page.read_text()
        self.assertNotIn('<script>bad()', html)
        self.assertNotIn('private note', html)
        payload = html.split('id="data">', 1)[1].split('</script>', 1)[0]
        self.assertEqual(json.loads(payload), json.loads(invoke('--json')))
        page.write_text('keep')
        invoke(expected=2)
        invoke('--output', alias, '--force', expected=2)
        invoke('--output', paths[0], '--force', expected=2)
        self.assertEqual(paths[0].read_bytes(), original)
        self.assertEqual(page.read_text(), 'keep')
        invoke('--force')
        self.assertEqual(page.read_text(), html)
        dump(paths[0], {'schema_version': 1})
        invoke('--force', expected=2)
        self.assertEqual(page.read_text(), html)
