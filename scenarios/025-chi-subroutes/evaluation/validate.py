"""Compile the historical GOPATH layout and report individual Go test results."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

tests = {
    'TestForkParent': 'The fork propagates its router parent context to HTTP handlers',
    'TestForkScopedContext': 'Upstream slash handling preserves per-request metadata and nested parameters',
    'TestScopedStrip': 'Nested paths retain both parameters and middleware scope',
    'TestScopedRedirect': 'Redirects use the effective subrouter path',
    'TestEmptyChild': 'An empty mounted router reports the explicit diagnostic',
    'TestStripSlashes': 'Root stripping still uses the request URL',
    'TestStripSlashesInRoute': 'Migrate the incoming nested-route regression to v2',
    'TestRedirectSlashes': 'Root redirects still work',
}

# The historical root test suite has unused debug variables on Go 1.19.
# Build both packages and run the slash tests without the unrelated testify suite.
package = 'github.com/pressly/chi'
root = Path('/tmp/go/src') / package
for folder in (Path('.'), Path('middleware')):
    (root / folder).mkdir(parents=True)
    for source in folder.glob('*.go'):
        if source.name.endswith('_test.go') and source.name not in ('strip_test.go', 'middleware_test.go'):
            continue
        shutil.copyfile(source, root / source)
# The independent probes can still run when a candidate breaks a visible test.
(root / 'probes').mkdir()
shutil.copyfile('/evaluation/routes_test.go', root / 'probes/routes_test.go')
# /tmp is mounted noexec. Put test executables in the disposable checkout.
os.environ['GOTMPDIR'] = tempfile.mkdtemp(dir='/repository')
build = subprocess.run(['go', 'build', package, package + '/middleware'],
                       capture_output=True, text=True)
run = subprocess.run(
    ['go', 'test', '-json', '-vet=off', '-count=1', '-timeout=15s',
     '-run', '^(' + '|'.join(tests) + ')$', package + '/probes', package + '/middleware'],
    capture_output=True, text=True)
results = {}
diagnostics = {}
for line in run.stdout.splitlines():
    if not line.startswith('{'):
        continue
    event = json.loads(line)
    if 'Test' in event:
        name = event['Test']
        results[name] = event['Action']
        if event['Action'] == 'output':
            diagnostics[name] = (diagnostics.get(name, '') + event['Output'])[:600]
checks = [dict(id='build', category='validity', description='Router and middleware compile',
               status='PASS' if build.returncode == 0 else 'FAIL', diagnostic=build.stderr[:600]),
          dict(id='go-test', category='functional', description='Selected Go test packages pass',
               status='PASS' if run.returncode == 0 else 'FAIL',
               diagnostic='' if run.returncode == 0 else (run.stderr + run.stdout[-600:])[:850])]
for name, description in tests.items():
    action = results.get(name, 'not run')
    checks.append(dict(id=name, category='functional', description=description,
                       status='PASS' if action == 'pass' else 'FAIL',
                       diagnostic='' if action == 'pass' else diagnostics.get(name, action)))
print(json.dumps(dict(schema_version=1, checks=checks)))
