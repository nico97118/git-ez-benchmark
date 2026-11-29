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
import sys
from html.parser import HTMLParser
sys.path.insert(0,'/repository')
class Page(HTMLParser):
    def __init__(self): super().__init__(); self.tags=[]; self.text=[]
    def handle_starttag(self,tag,attrs): self.tags.append((tag,dict(attrs)))
    def handle_data(self,data): self.text.append(data)
def page(**changes):
    from render import render
    context={'title':'Catalog','promotion':'Sale','products':[{'sku':'a','name':'Apple','stock':2},{'sku':'b','name':'Berry','stock':0}]}
    context.update(changes)
    result=Page(); result.feed(render(context)); return result
record('template-render','validity','Templates and imports render',lambda: bool(page().tags))
record('baseline','functional','Catalog title and product text survive',lambda: all(x in ''.join(page().text) for x in ['Catalog','Apple','Berry']))
record('product-identity','functional','Each product keeps its SKU identity',lambda: [a['data-sku'] for t,a in page().tags if t=='li']==['a','b'])
record('stock','functional','Only unavailable products have a disabled buy button',lambda: ['disabled' in a for t,a in page().tags if t=='button']==[False,True])
record('promotion','functional','Promotion is visible when supplied',lambda: any(t=='aside' and a.get('class')=='promotion' for t,a in page().tags))
record('no-promotion','functional','No promotion block for an empty offer',lambda: not any(t=='aside' for t,a in page(promotion='').tags))
record('title-escape','functional','HTML in the title remains text',lambda: not any(t=='script' for t,a in page(title='<script>alert(1)</script>').tags))
record('card-escape','functional','HTML in a product stays text after macro extraction',lambda: not any(t=='img' for t,a in page(products=[{'sku':'x','name':'<img src=x onerror=alert(1)>','stock':0}]).tags))
record('promotion-escape','functional','Promotion text remains escaped',lambda: not any(t=='script' for t,a in page(promotion='<script>alert(2)</script>').tags))
record('empty','functional','Empty catalogs have no phantom items',lambda: not any(t=='li' for t,a in page(products=[]).tags))

print(json.dumps({'schema_version': 1, 'checks': checks}))
