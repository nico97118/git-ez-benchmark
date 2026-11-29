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
record('syntax', 'validity', 'JavaScript module parses', lambda: build(['node', '--check', 'loader.js']))
HARNESS = """
import {loadMany} from './loader.js';
const mode = process.argv[1];
const calls=[];
const load=async id=>{calls.push(id); if(id==='bad') throw Error('missing'); return id.toUpperCase();};
let output;
if(mode==='baseline') output=await loadMany(['a','b'],load);
if(mode==='order') output=await loadMany(['b','a','b'],load);
if(mode==='dedup') {await loadMany(['a','a','b'],load);output=calls;}
if(mode==='failure') output=await loadMany(['a','bad','b'],load,'unavailable');
if(mode==='combined') {const values=await loadMany(['bad','a','bad'],load,0);output={values,calls};}
if(mode==='empty') output=await loadMany([],load);
if(mode==='concurrent') {
  let release; const gate=new Promise(resolve=>release=resolve); let started=0;
  const task=loadMany(['a','b'], async id=>{started++; await gate; return id;});
  for(let i=0;i<8;i++) await Promise.resolve();
  const parallel=started===2; release(); await task; output=parallel;
}
if(mode==='scope') {await loadMany(['a'],load);await loadMany(['a'],load);output=calls;}
console.log(JSON.stringify(output));
"""
def probe(mode, expected):
    return expect(command(['node', '--input-type=module', '-e', HARNESS, mode]), json.dumps(expected,separators=(',',':')))
for cid, description, mode, expected in [
 ('baseline','Existing successful loads remain usable','baseline',['A','B']),
 ('order','Input order and duplicate output slots survive batching','order',['B','A','B']),
 ('dedup','Repeated keys cause only one load per batch','dedup',['a','b']),
 ('fallback','A failed request does not reject the batch','failure',['A','unavailable','B']),
 ('interaction','Failed duplicate requests are deduplicated and use a falsy fallback','combined',{'values':[0,'A',0],'calls':['bad','a']}),
 ('empty','An empty batch resolves to an empty array','empty',[]),
 ('concurrency','Distinct requests start before either completes','concurrent',True),
 ('scope','Deduplication does not leak across separate batches','scope',['a','a']),
]: record(cid,'functional',description,lambda mode=mode,expected=expected:probe(mode,expected))

print(json.dumps({'schema_version': 1, 'checks': checks}))
