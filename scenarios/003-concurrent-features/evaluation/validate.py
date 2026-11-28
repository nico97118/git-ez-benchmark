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
record('existing', 'functional', 'Preserve existing behavior', lambda: app.format_items(["a"]) == "a")
record('upstream', 'functional', 'Preserve upstream behavior', lambda: app.format_items(["", "a", ""]) == "a")
record('feature', 'functional', 'Preserve feature behavior', lambda: app.format_items(["b", "a"]) == "a, b")
record('interaction', 'functional', 'Preserve interaction behavior', lambda: app.format_items(["b", "", "a", ""]) == "a, b")
record('edge', 'functional', 'Preserve edge behavior', lambda: app.format_items([]) == "")
print(json.dumps({'schema_version': 1, 'checks': checks}))
