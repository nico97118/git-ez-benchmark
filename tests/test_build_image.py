"""Exercise custom CA build contexts without Docker or model calls."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('openssl'), 'openssl is needed for a local test CA')
class BuildImageTests(unittest.TestCase):
    def test_ca_bundle_context_and_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(
                ['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                 '-keyout', str(root / 'key'), '-out', str(root / 'ca.pem'),
                 '-subj', '/CN=benchmark-test', '-days', '1'],
                check=True, capture_output=True)
            certificate = (root / 'ca.pem').read_text()
            bundle = root / 'bundle.pem'
            bundle.write_text(certificate * 2)
            marker = root / 'context-path'
            docker = root / 'docker'
            docker.write_text('''#!/usr/bin/env python3
import os, pathlib, sys
context = pathlib.Path(sys.argv[-1])
certificates = sorted((context / 'certificates').glob('*.crt'))
assert len(certificates) == 2
assert all('BEGIN CERTIFICATE' in p.read_text() for p in certificates)
assert {p.name for p in context.iterdir()} == {'Dockerfile', 'certificates'}
pathlib.Path(os.environ['TEST_CONTEXT_PATH']).write_text(str(context))
''')
            docker.chmod(0o755)
            env = os.environ | {'PATH': str(root) + os.pathsep + os.environ['PATH'],
                                'TEST_CONTEXT_PATH': str(marker)}
            command = [str(ROOT / 'scripts/build-image.sh'), '--ca-bundle', str(bundle)]
            subprocess.run(command, cwd=ROOT, env=env, check=True, capture_output=True)
            self.assertFalse(Path(marker.read_text()).exists())
            for content in ['invalid', certificate + (root / 'key').read_text(),
                            '-----BEGIN CERTIFICATE-----\ninvalid\n-----END CERTIFICATE-----']:
                with self.subTest(content=content[:30]):
                    marker.unlink(missing_ok=True)
                    bundle.write_text(content)
                    result = subprocess.run(command, cwd=ROOT, env=env,
                                            capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Invalid CA bundle', result.stderr)
                    self.assertFalse(marker.exists(), 'Docker must not run for invalid input')
