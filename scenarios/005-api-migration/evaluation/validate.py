"""Hidden deterministic behavioral checks; outputs only the evaluation contract."""
import ast
import importlib
import json
from pathlib import Path
import sys
import time
sys.path.insert(0, '/repository')
checks = []
def record(cid, category, description, action):
    start = time.monotonic()
    try:
        good = action()
        status, diagnostic = ('PASS' if good else 'FAIL'), ''
    except Exception as error:
        status, diagnostic = 'FAIL', type(error).__name__ + ': ' + str(error)
    checks.append(dict(id=cid, category=category, description=description,
                       status=status, diagnostic=diagnostic, duration=time.monotonic()-start))
def syntax():
    for file in Path('/repository').glob('*.py'):
        ast.parse(file.read_text())
    return True
record('syntax', 'validity', 'Python source parses', syntax)
app = None
try:
    app = importlib.import_module('app')
except Exception:
    pass
record('feature', 'functional', 'Preserve feature behavior', lambda: app.cost([(3, 2)]) == 6)
record('upstream', 'functional', 'Preserve upstream behavior', lambda: app.cost([(3, 2)], discount=2) == 4)
record('cross-file', 'functional', 'Preserve cross-file behavior', lambda: __import__("client").run() == 8)
record('edge', 'functional', 'Preserve edge behavior', lambda: app.cost([], discount=9) == 0)
record('clamp', 'functional', 'Preserve clamp behavior', lambda: app.cost([(1, 1)], discount=5) == 0)
print(json.dumps({'schema_version': 1, 'checks': checks}))
