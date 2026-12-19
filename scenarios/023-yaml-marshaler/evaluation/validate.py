"""Run independent tests and the upstream encoder table without downloading check.v1."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

checks = []


def check(key, description, passed, diagnostic='', category='functional'):
    checks.append(dict(id=key, description=description, category=category,
                       status='PASS' if passed else 'FAIL',
                       diagnostic='' if passed else diagnostic[:650]))


# /tmp is noexec. Keep Go's test binaries on the disposable repository mount.
os.environ['GOTMPDIR'] = tempfile.mkdtemp(dir='/repository')
package = 'gopkg.in/yaml.v2'
root = Path('/tmp/go/src') / package
root.mkdir(parents=True)
for path in Path('.').glob('*.go'):
    if not path.name.endswith('_test.go'):
        shutil.copyfile(path, root / path.name)
build = subprocess.run(['go', 'build', package], capture_output=True, text=True)
check('build', 'The v2 encoder builds', build.returncode == 0, build.stderr, 'validity')

probes = root / 'probes'
probes.mkdir()
shutil.copyfile('/evaluation/marshal_test.go', probes / 'marshal_test.go')
tests = {
    'TestNilDocument': 'A nil document becomes null while zero values retain their types',
    'TestReplacement': 'Custom replacements run once at the root and inside a struct',
    'TestNilReplacement': 'A successful nil replacement produces a YAML null',
    'TestMarshalerError': 'Custom errors survive even when the replacement is nil',
    'TestOrderedMap': 'Ordered keys, nulls and custom Unicode values compose',
}

# Use the actual table from the candidate's tests. The remainder depends on
# gopkg.in/check.v1, which is not part of this historical checkout.
fmt = subprocess.run(['gofmt', 'encode_test.go'], capture_output=True, text=True)
decoder = subprocess.run(['gofmt', 'decode_test.go'], capture_output=True, text=True)
table = re.search(r'^var marshalTests = .*?^}$', fmt.stdout, re.M | re.S)
integer = re.search(r'^var marshalIntTest = .*$', fmt.stdout, re.M)
types = re.findall(r'^type inline[BC] struct \{.*?^}', decoder.stdout, re.M | re.S)
ready = (fmt.returncode == decoder.returncode == 0 and table and integer and len(types) == 2
         and '"gopkg.in/yaml.v2"' in fmt.stdout)
packages = [package + '/probes']
if ready:
    upstream = root / 'upstream'
    upstream.mkdir()
    harness = Path('/evaluation/upstream_test.go').read_text()
    # Modern reflection hides the unexported embedded inlineC field. Export
    # the fixture type in this disposable adapter so the expected output stays intact.
    fixtures = '\n'.join([*types, integer[0], table[0]]).replace('inlineC', 'InlineC')
    (upstream / 'table_test.go').write_text(harness + '\n' + fixtures)
    packages.append(package + '/upstream')
tests['TestMarshalTable'] = 'The v2 encoder table passes with the incoming nil regression'

run = subprocess.run(['go', 'test', '-json', '-vet=off', '-count=1', '-timeout=15s', *packages],
                     capture_output=True, text=True)
passed = set()
diagnostics = {}
for line in run.stdout.splitlines():
    if not line.startswith('{'):
        continue
    event = json.loads(line)
    name = event.get('Test')
    if event['Action'] == 'pass':
        passed.add(name)
    if event['Action'] == 'output' and name:
        diagnostics[name] = diagnostics.get(name, '') + event['Output']
check('go-test', 'Go test packages finish successfully', run.returncode == 0,
      run.stderr or run.stdout[-600:])
for name, description in tests.items():
    detail = diagnostics.get(name, run.stderr or 'Test did not run')
    if name == 'TestMarshalTable' and not ready:
        detail = fmt.stderr or decoder.stderr or 'Missing v2 test table or import'
    check(name, description, name in passed, detail)
print(json.dumps(dict(schema_version=1, checks=checks)))
