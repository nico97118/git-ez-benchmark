"""Compile the historical GOPATH layout and report individual Go test results."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

package = 'github.com/pressly/chi'
middleware = package + '/middleware'
probes = package + '/probes'
tests = {
    (probes, 'TestForkParent'): 'The fork propagates its router parent context to HTTP handlers',
    (probes, 'TestForkScopedContext'): 'Upstream slash handling preserves per-request metadata and nested parameters',
    (probes, 'TestScopedStrip'): 'Nested paths retain both parameters and middleware scope',
    (probes, 'TestScopedRedirect'): 'Redirects use the effective subrouter path',
    (probes, 'TestEmptyChild'): 'An empty mounted router reports the explicit diagnostic',
    (middleware, 'TestStripSlashes'): 'Root stripping still uses the request URL',
    (middleware, 'TestRedirectSlashes'): 'Root redirects still work',
}

# The historical root test suite has unused debug variables on Go 1.19.
# Build both packages and run the slash tests without the unrelated testify suite.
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
build = subprocess.run(['go', 'build', package, middleware],
                       capture_output=True, text=True)


def go_test(*packages):
    run = subprocess.run(
        ['go', 'test', '-json', '-vet=off', '-count=1', '-timeout=15s', *packages],
        capture_output=True, text=True)
    results = {}
    diagnostics = {}
    for line in run.stdout.splitlines():
        if not line.startswith('{'):
            continue
        event = json.loads(line)
        key = event['Package'], event.get('Test')
        if event['Action'] == 'output':
            diagnostics[key] = (diagnostics.get(key, '') + event['Output'])[:600]
        else:
            results[key] = event['Action']
    return run, results, diagnostics


run, results, diagnostics = go_test(probes, middleware)
checks = [dict(id='build', category='validity', description='Router and middleware compile',
               status='PASS' if build.returncode == 0 else 'FAIL', diagnostic=build.stderr[:600]),
          dict(id='go-test', category='functional', description='Selected Go test packages pass',
               status='PASS' if run.returncode == 0 else 'FAIL',
               diagnostic='' if run.returncode == 0 else (run.stderr + run.stdout[-600:])[:850])]
for key, description in tests.items():
    _, name = key
    action = results.get(key, 'not run')
    checks.append(dict(id=name, category='functional', description=description,
                       status='PASS' if action == 'pass' else 'FAIL',
                       diagnostic='' if action == 'pass' else diagnostics.get(key, action)))

# A ported test may be renamed or folded into another test. It must catch
# the old full-path bug without help from the independent probes.
caught = []
if results.get((middleware, None)) == 'pass':
    folder = root / 'middleware'
    subprocess.run(['gofmt', '-w', '-r', 'StripSlashes -> candidateStripSlashes',
                    folder / 'strip.go'], check=True)
    shutil.copyfile('/evaluation/global_path.go', folder / 'global_path.go')
    broken, actions, _ = go_test(middleware)
    if broken.returncode == 1:
        caught = [name for (pkg, name), action in actions.items()
                  if name and action == 'fail' and results.get((pkg, name)) == 'pass']
checks.append(dict(id='scoped-strip-regression', category='functional',
                   description='A middleware test detects stripping the full URL inside a group',
                   status='PASS' if caught else 'FAIL',
                   diagnostic=', '.join(caught) if caught else 'No passing test caught the regression'))
print(json.dumps(dict(schema_version=1, checks=checks)))
