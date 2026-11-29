"""Offline hidden behavioral checks, independent of implementation details."""
import json
import subprocess
import time
from pathlib import Path
checks = []
def record(cid, category, description, action):
    start = time.monotonic()
    try:
        assert action(), description
        status, diagnostic = 'PASS', ''
    except Exception as error:
        status, diagnostic = 'FAIL', type(error).__name__ + ': ' + str(error)
    checks.append(dict(id=cid, category=category, description=description,
                       status=status, diagnostic=diagnostic, duration=time.monotonic()-start))
def command(argv, **kwargs):
    return subprocess.run(argv, capture_output=True, text=True, timeout=25, **kwargs)
def expect(result, expected):
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected, f'expected {expected!r}, got {result.stdout!r}; {result.stderr}'
    return True
def build(argv):
    result = command(argv)
    assert result.returncode == 0, result.stderr
    return True
def no_markers():
    tracked = command(['git', 'ls-files'])
    assert tracked.returncode == 0, tracked.stderr
    return all(not (line.startswith(('<<<<<<< ', '>>>>>>> ')) or line == '=======')
               for name in tracked.stdout.splitlines() for line in Path(name).read_text().splitlines())
record('conflict-markers', 'validity', 'No residual conflict markers in tracked files', no_markers)
record('typecheck', 'validity', 'Strict TypeScript checks the migrated response and view', lambda: build(['tsc','--strict','--target','ES2020','--module','commonjs','--outDir','.bench','model.ts','view.ts']))
HARNESS="const {render}=require('./.bench/view.js');console.log(render(JSON.parse(process.argv[1])));"
def render(data, expected): return expect(command(['node','-e',HARNESS,json.dumps(data)]),expected)
record('baseline','functional','Ordinary profile name remains displayed',lambda:render({'ok':True,'value':{'admin':False,'profile':{'displayName':'Ada'}}},'Ada'))
record('error-union','functional','Failed response is handled without accessing a user',lambda:render({'ok':False,'reason':'not found'},'Error: not found'))
record('null-name','functional','Null name receives the fallback',lambda:render({'ok':True,'value':{'admin':False,'profile':{'displayName':None}}},'Anonymous'))
record('admin','functional','Admin badge survives the migrated nested profile',lambda:render({'ok':True,'value':{'admin':True,'profile':{'displayName':'Ada'}}},'Ada [admin]'))
record('empty-name','functional','Explicit empty display name is preserved',lambda:render({'ok':True,'value':{'admin':False,'profile':{'displayName':''}}},''))
record('interaction','functional','Admin badge and null-name fallback work together',lambda:render({'ok':True,'value':{'admin':True,'profile':{'displayName':None}}},'Anonymous [admin]'))

print(json.dumps({'schema_version': 1, 'checks': checks}))
