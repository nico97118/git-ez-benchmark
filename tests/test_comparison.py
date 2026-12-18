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
