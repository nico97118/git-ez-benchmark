"""Catalog filters must agree across listing and campaign planning."""
from pathlib import Path
import unittest

from benchmark.scenarios import behavior, load, resolve_id, select

ROOT = Path(__file__).resolve().parents[1]


class SelectionTests(unittest.TestCase):
    def test_catalog(self):
        cases = select(ROOT)
        self.assertEqual(len({data['id'] for _, data, _ in cases}), 19)
        self.assertEqual(len(cases), 35)
        self.assertEqual(sum(behavior(data) == 'clean' for _, data, _ in cases), 2)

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
