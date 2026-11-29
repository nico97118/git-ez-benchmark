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
import os
# Hidden harness is introduced only in the disposable evaluation repository.
Path('probe.go').write_text("""package main
import ("fmt"; "os"; "strconv"; "strings")
func main() {
 after,_:=strconv.Atoi(os.Args[1]);limit,_:=strconv.Atoi(os.Args[2]);inc:=os.Args[3]=="true"
 items:=[]Item{{5,false},{2,true},{4,false},{1,false},{3,true}}
 got:=List(items,after,limit,inc); ids:=[]string{}
 for _,v:=range got {ids=append(ids,strconv.Itoa(v.ID))}
 fmt.Println(strings.Join(ids,","))
 if items[0].ID != 5 {panic("input slice mutated")}
}
""")
record('compile','validity','Go pagination API and caller compile offline',lambda:build(['go','build','-o','.bench-page','page.go','probe.go']))
def page(after,limit,archived,expected):return expect(command(['./.bench-page',str(after),str(limit),str(archived).lower()]),expected)
for cid,desc,args in [
 ('baseline','All records remain available when explicitly requested',(0,10,True,'1,2,3,4,5')),
 ('cursor','Cursor is exclusive and results are ordered',(2,10,True,'3,4,5')),
 ('archive','Archived records are excluded by default',(0,10,False,'1,4,5')),
 ('interaction','Limit counts visible records after cursor and filtering',(1,2,False,'4,5')),
 ('limit','Limit preserves stable ascending order',(0,2,True,'1,2')),
 ('zero','Zero limit produces an empty page',(0,0,False,'')),
 ('past-end','Cursor past the last record produces an empty page',(99,2,False,'')),
 ('negative-limit','Negative limit produces an empty page',(0,-1,True,'')),
]:record(cid,'functional',desc,lambda args=args:page(*args))

print(json.dumps({'schema_version': 1, 'checks': checks}))
