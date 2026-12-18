"""Public results are portable and independent of private evidence."""
from pathlib import Path
import tempfile
import unittest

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
        doc = new_report('demo', expand(ROOT, {}, PROFILE))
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
        self.assertEqual(summary['success'], 34)
        self.assertEqual(summary['behaviors']['resolution'], {'success': 30, 'planned': 31})
        page = render(self.path).read_text()
        self.assertIn('false_abstention', page)
        self.assertNotIn('<script>', page)
        self.assertNotIn('private note', self.path.read_text())
        self.assertNotIn('/private/binary', self.path.read_text())

    def test_missing_is_not_zero(self):
        doc = new_report('demo', expand(ROOT, {}, PROFILE, filters={'ids': ['001']}))
        finish(doc['cases'][0], {'status': 'SUCCESS', 'resolution': resolution(example('native-success'))})
        save(self.path.parent, doc)
        self.assertEqual(doc['summary']['completed'], 1)
        self.assertEqual(doc['cases'][0]['metrics']['llm.model_calls']['value'], 0)
        self.assertIn('pending', render(self.path).read_text())
