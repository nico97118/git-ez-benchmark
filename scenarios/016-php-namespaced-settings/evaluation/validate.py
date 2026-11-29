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
record('syntax','validity','PHP configuration reader parses',lambda:build(['php','-l','settings.php']))
HARNESS="require 'settings.php'; $c=json_decode($argv[1],true); echo json_encode(setting($c,$argv[2],$argv[3],json_decode($argv[4],true)));"
def setting(config,section,key,default,expected):return expect(command(['php','-r',HARNESS,json.dumps(config),section,key,json.dumps(default)]),json.dumps(expected,separators=(',',':')))
for cid,desc,args in [
 ('baseline','Configured value is returned',({'web':{'limit':5}},'web','limit',10,5)),
 ('namespace','Same key in different sections is independent',({'web':{'limit':5},'jobs':{'limit':2}},'jobs','limit',10,2)),
 ('null','Explicit null disables a setting rather than choosing default',({'web':{'limit':None}},'web','limit',10,None)),
 ('false','Explicit false remains false',({'web':{'limit':False}},'web','limit',True,False)),
 ('zero','Explicit zero remains zero',({'web':{'limit':0}},'web','limit',10,0)),
 ('missing-key','Missing key uses default',({'web':{}},'web','limit',10,10)),
 ('missing-section','Missing section uses default',({},'jobs','limit',10,10)),
 ('empty','Empty string remains an intentional value',({'web':{'limit':''}},'web','limit','fallback','')),
]:record(cid,'functional',desc,lambda args=args:setting(*args))

print(json.dumps({'schema_version': 1, 'checks': checks}))
