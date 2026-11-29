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
Path('Probe.java').write_text('public class Probe { public static void main(String[] args) { System.out.println(Route.matches(args[0],args[1],args[2],args[3])); } }\n')
record('compile','validity','Java router and migrated caller compile',lambda:build(['javac','-d','.bench','Route.java','Probe.java']))
def route(prefix,path,allowed,method,expected):return expect(command(['java','-cp','.bench','Probe',prefix,path,allowed,method]),str(expected).lower())
for cid,desc,args in [
 ('baseline','Route matches its exact path',('/admin','/admin','GET','GET',True)),
 ('child','Route matches a child path',('/admin','/admin/users','GET','GET',True)),
 ('boundary','Prefix does not match an unrelated segment',('/admin','/administrator','GET','GET',False)),
 ('query','Query strings do not break an exact path match',('/admin','/admin?view=all','GET','GET',True)),
 ('method','Wrong HTTP method is rejected',('/admin','/admin','POST','GET',False)),
 ('head','HEAD can use a GET route',('/admin','/admin','GET','HEAD',True)),
 ('interaction','HEAD still obeys the secure path boundary',('/admin','/administer?x=1','GET','HEAD',False)),
 ('wildcard','Wildcard method retains path validation',('/admin','/admin/a','*','DELETE',True)),
 ('root','Root prefix matches any absolute path',('/','/public','GET','GET',True)),
]:record(cid,'functional',desc,lambda args=args:route(*args))

print(json.dumps({'schema_version': 1, 'checks': checks}))
