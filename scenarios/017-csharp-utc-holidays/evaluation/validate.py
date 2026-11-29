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
Path('Probe.cs').write_text("""using System;
using System.Collections.Generic;
using System.Globalization;
public class Probe {
 public static void Main(string[] args) {
  var at=DateTimeOffset.Parse(args[0], CultureInfo.InvariantCulture);
  var holidays=new HashSet<string>(args[1].Split(','));
  Console.WriteLine(Schedule.CanRun(at,holidays) ? "true" : "false");
 }
}
""")
record('compile','validity','C# scheduling API and caller compile without NuGet',lambda:build(['mcs','-out:.bench-schedule.exe','Schedule.cs','Probe.cs']))
def schedule(at,holidays,expected):return expect(command(['mono','.bench-schedule.exe',at,','.join(holidays)]),str(expected).lower())
for cid,desc,args in [
 ('weekday','Ordinary weekday is eligible',('2026-11-23T12:00:00+00:00',[],True)),
 ('weekend','Weekend is excluded',('2026-11-22T12:00:00+00:00',[],False)),
 ('utc-weekday','Local Saturday is eligible when UTC is Friday',('2026-11-28T00:30:00+02:00',[],True)),
 ('utc-weekend','Local Friday is ineligible when UTC is Saturday',('2026-11-27T23:30:00-02:00',[],False)),
 ('holiday','Configured holiday is excluded',('2026-11-23T12:00:00+00:00',['2026-11-23'],False)),
 ('interaction','Holiday lookup uses UTC date rather than local date',('2026-11-28T00:30:00+02:00',['2026-11-27'],False)),
 ('local-holiday','A holiday on the local date alone does not disable a different UTC day',('2026-11-28T00:30:00+02:00',['2026-11-28'],True)),
]:record(cid,'functional',desc,lambda args=args:schedule(*args))

print(json.dumps({'schema_version': 1, 'checks': checks}))
