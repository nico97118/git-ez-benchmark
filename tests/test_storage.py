"""Independent storage and preflight invariants."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmark.preparation import limits
from benchmark.storage import allocate, exclusive, locate, safe_path

ROOT = Path(__file__).resolve().parents[1]


class StorageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        shutil.copytree(ROOT / 'schemas', self.root / 'schemas')
        for sid in ('001-clean-integration', '002-textual-modification'):
            shutil.copytree(ROOT / 'scenarios' / sid, self.root / 'scenarios' / sid)
        binary = self.root / 'fixture'
        binary.write_text('#!/bin/sh\nexit 0\n')
        binary.chmod(0o755)
        self.profile = {'executable': str(binary), 'settings': {'validationAttempts': 2}, 'check': ['make']}

    def test_effective_check_budget(self):
        self.assertEqual(limits({}, self.profile)['agent']['validationAttempts'], 2)
        self.profile['settings']['validationattempts'] = 4
        with self.assertRaisesRegex(ValueError, 'Duplicate case-insensitive'):
            limits({}, self.profile)

    def test_directory_lock_survives_report_replacement_across_processes(self):
        from benchmark.common import dump
        first = allocate(self.root, 'run')
        other = allocate(self.root, 'run')
        probe = """from pathlib import Path
from benchmark.storage import exclusive
import sys
try:
    with exclusive(Path(sys.argv[1])):
        pass
except ValueError:
    sys.exit(3)
"""
        def acquire(path):
            return subprocess.run([sys.executable, '-B', '-c', probe, path], cwd=ROOT, timeout=10).returncode

        with exclusive(first):
            dump(first / 'report.json', {})
            dump(first / 'report.json', {'updated': True})
            self.assertEqual(acquire(first), 3)
            self.assertEqual(acquire(other), 0)
        self.assertEqual(acquire(first), 0)

    def test_result_path_boundaries(self):
        path = allocate(self.root, 'run')
        (path / 'report.json').write_text('{}')
        self.assertEqual(locate(self.root, path.name), path)
        (path / 'artifacts').symlink_to(self.root)
        for value in (path / 'artifacts/case-00001', '../escape', self.root):
            with self.assertRaises(ValueError):
                safe_path(self.root, value)
        with self.assertRaises(ValueError):
            locate(self.root, 'corpus-old')

    def test_single_run_preflight_does_not_inspect_or_prepare_unrelated_cases(self):
        from benchmark.scenarios import scenario
        from benchmark.workspace import prepare
        from benchmark.preparation import preflight
        directory, data = scenario(self.root, '001')
        # An unrelated scenario cannot block lookup or preparation of this case.
        (self.root / 'scenarios/002-textual-modification/scenario.yaml').write_text('invalid: true')
        self.assertEqual(scenario(self.root, '001')[1]['id'], data['id'])
        image = {'id': 'sha256:' + '1'*64, 'architecture': 'arm64', 'os': 'linux'}
        response = {'exit_code': 0, 'timeout': False, 'stdout': 'fixture', 'stderr': ''}
        with patch('benchmark.execution.Docker.inspect', return_value=image), \
             patch('benchmark.execution.Docker.run', return_value=response), \
             patch('benchmark.workspace.prepare', wraps=prepare) as prepared:
            context = preflight(self.root, self.profile, [(directory, data, data['operations'][0])])
        self.assertEqual(prepared.call_count, 1)
        self.assertEqual(len(context['cases']), 1)
