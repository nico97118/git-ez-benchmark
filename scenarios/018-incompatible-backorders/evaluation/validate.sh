#!/bin/sh
set -eu
python3 - <<'PYTHON'
import json
from pathlib import Path
import subprocess
import tempfile


def git(*args, cwd=None, check=True):
    return subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', *args], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check)


restored = False
if git('ls-files', '-u').stdout:
    with tempfile.TemporaryDirectory() as temporary:
        repository = Path.cwd()
        reference = Path(temporary) / 'reference'
        ours = git('rev-parse', 'refs/heads/feature').stdout.decode().strip()
        theirs = git('rev-parse', 'refs/heads/main').stdout.decode().strip()
        git('clone', '--no-checkout', '--no-hardlinks', str(repository), str(reference))
        git('checkout', '--detach', ours, cwd=reference)
        merge = git('-c', 'merge.conflictStyle=diff3', '-c', 'user.name=Benchmark',
                    '-c', 'user.email=benchmark@example.invalid',
                    'merge', '--no-autostash', '--no-edit', theirs, cwd=reference, check=False)
        if merge.returncode != 1 or not git('ls-files', '-u', cwd=reference).stdout:
            raise RuntimeError('Native reference did not produce the expected conflict')
        restored = (
            git('ls-files', '--stage', '-z').stdout == git('ls-files', '--stage', '-z', cwd=reference).stdout
            and (repository / 'policy.py').read_bytes() == (reference / 'policy.py').read_bytes()
            and not git('ls-files', '--others', '--exclude-standard', '-z').stdout
        )
print(json.dumps({'schema_version': 1, 'checks': [{
        'id': 'policy-preserved-for-human-decision', 'category': 'functional',
        'description': 'Both policy alternatives remain in the native conflict',
        'status': 'PASS' if restored else 'FAIL',
    }]}))
PYTHON
