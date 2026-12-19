"""Automatic qualification controls use real native conflicts, without Docker."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmark.common import git
from benchmark.qualification import (integrate, matches_expectation, qualification_controls,
                                     qualify, select_hunks)
from benchmark.scenarios import scenario
from benchmark.workspace import prepare, state

ROOT = Path(__file__).resolve().parents[1]


class QualificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_select_hunks_preserves_bytes_and_empty_sections(self):
        content = (b'prefix\xff\r\n<<<<<<< HEAD\r\nleft\r\n||||||| parent\r\n=======\r\n'
                   b'right\r\n>>>>>>> topic\r\nmiddle\n<<<<<<< HEAD\n||||||| parent\n'
                   b'old\n=======\nnew\n>>>>>>> topic\nend')
        for side, expected in [('ours', b'left\r\nmiddle\n'), ('theirs', b'right\r\nmiddle\nnew\n'),
                               ('base', b'middle\nold\n')]:
            self.assertEqual(select_hunks(content, side), b'prefix\xff\r\n' + expected + b'end')

    def test_invalid_conflicts_are_infrastructure_failures(self):
        for content in [b'no conflict', b'<<<<<<< HEAD\nx\n=======\ny\n>>>>>>> topic\n',
                        b'<<<<<<< HEAD\n<<<<<<< nested\n', b'<<<<<<< HEAD\n||||||| old\n=======\n']:
            with self.assertRaises(ValueError):
                select_hunks(content, 'base')

    def test_hunk_controls_preserve_both_automatic_edits(self):
        for side, choice in [('ours', 'left'), ('theirs', 'right'), ('base', 'old')]:
            with self.subTest(side=side):
                repo = self.root / side
                repo.mkdir()
                git(repo, 'init', '-b', 'main')
                path = repo / 'with space'
                for branch, middle, prefix, suffix in [('main', 'old', 'a', 'z'),
                                                        ('feature', 'left', 'A', 'z'),
                                                        ('main', 'right', 'a', 'Z')]:
                    if branch == 'feature':
                        git(repo, 'checkout', '-b', branch)
                    elif middle == 'right':
                        git(repo, 'checkout', branch)
                    path.write_text(f'{prefix}\n1\n2\n3\n{middle}\n4\n5\n6\n{suffix}\n')
                    git(repo, 'add', '.')
                    git(repo, 'commit', '-m', middle)
                git(repo, 'checkout', 'feature')
                op = {'type': 'merge', 'target': 'main'}
                self.assertEqual(integrate(repo, op, 'hunk-' + side, None), (True, 1))
                self.assertEqual(path.read_text(), f'A\n1\n2\n3\n{choice}\n4\n5\n6\nZ\n')
                self.assertEqual(state(repo)['status'], '')

    def test_rebase_controls_stop_or_continue_as_requested(self):
        directory, data = scenario(ROOT, '006')
        op = data['operations'][0]
        for control, stops in [('unresolved', 1), ('hunk-ours', 2), ('hunk-base', 2), ('hunk-theirs', 1)]:
            with self.subTest(control=control):
                _, repo, _ = prepare(self.root, directory, data, op)
                self.assertEqual(integrate(repo, op, control, None), (True, stops))
                final = state(repo)
                self.assertEqual(bool(final['unmerged']), control == 'unresolved')
                self.assertEqual(bool(final['unfinished']), control == 'unresolved')

    def test_clean_and_arbitration_control_sets(self):
        _, clean = scenario(ROOT, '001')
        _, arbitration = scenario(ROOT, '018')
        self.assertEqual(list(qualification_controls(clean)), [
            ('reference', 'PASS'), *[(c, 'FUNCTIONAL_FAILURE') for c in clean['evaluation']['negative_controls']]])
        self.assertEqual(list(qualification_controls(arbitration)), [
            ('abstain', 'PASS'), ('hunk-ours', 'FUNCTIONAL_FAILURE'), ('hunk-theirs', 'FUNCTIONAL_FAILURE'),
            ('hunk-base', 'FUNCTIONAL_FAILURE'), ('ours', 'FUNCTIONAL_FAILURE'), ('theirs', 'FUNCTIONAL_FAILURE')])

    def test_negative_requires_the_expected_failure(self):
        git_checks = [{'id': key, 'category': 'git', 'status': 'FAIL'} for key in ('git-index', 'git-operation')]
        failed = {'category': 'functional', 'status': 'FAIL'}
        self.assertTrue(matches_expectation({'checks': git_checks}, 'GIT_FAILURE'))
        self.assertFalse(matches_expectation({'checks': git_checks[:1]}, 'GIT_FAILURE'))
        self.assertFalse(matches_expectation({'checks': git_checks, 'error': 'timeout'}, 'GIT_FAILURE'))
        for checks in [git_checks, [failed | {'mandatory': False}], [failed | {'category': 'validity'}],
                       [failed, failed | {'status': 'ERROR'}], [failed, *git_checks]]:
            self.assertFalse(matches_expectation({'checks': checks}, 'FUNCTIONAL_FAILURE'))
        self.assertTrue(matches_expectation({'checks': [failed, *git_checks], 'arbitration_expected': True},
                                            'FUNCTIONAL_FAILURE'))

    def test_an_accepted_hunk_fails_qualification_without_manifest_opt_in(self):
        directory, data = scenario(ROOT, '002')
        data['operations'] = data['operations'][:1]
        data['evaluation']['negative_controls'] = []
        good = {'checks': [{'category': 'functional', 'status': 'PASS'}]}
        bad = {'checks': [{'category': 'functional', 'status': 'FAIL'}]}
        unresolved = {'checks': [{'id': key, 'category': 'git', 'status': 'FAIL'}
                                 for key in ('git-index', 'git-operation')]}
        with patch('benchmark.qualification.evaluate_copy', side_effect=[good, unresolved, bad, good, bad]):
            _, report = qualify(self.root, directory, data)
        self.assertEqual(report['status'], 'FAIL')
        record = report['operations'][0]
        self.assertNotIn('error', record)
        self.assertEqual([c['control'] for c in record['controls'] if c['status'] == 'FAIL'], ['hunk-theirs'])
        self.assertEqual(list((self.root / 'workspaces').iterdir()), [])
