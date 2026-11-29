"""Hidden behavioral checks. No model, network or reference matching."""
import json
import subprocess
import time
from pathlib import Path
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
def command(argv, **kwargs):
    return subprocess.run(argv, capture_output=True, text=True, timeout=10, **kwargs)
def no_markers():
    tracked = command(["git", "ls-files"]).stdout.splitlines()
    return all(not (line.startswith(("<<<<<<< ", ">>>>>>> ")) or line == "=======")
               for name in tracked for line in Path(name).read_text().splitlines())
record("conflict-markers", "validity", "Tracked code, documentation and configuration contain no conflict markers", no_markers)
build = command(['cc', '-std=c11', '-Wall', '-Wextra', 'main.c', 'inventory.c', '-o', '/repository/.bench-inventory'])
def compiled():
    if build.returncode:
        raise AssertionError(build.stderr)
    return True
record('compile', 'validity', 'Inventory CLI and migrated API compile', lambda: compiled())
def accepts(stock, held, requested, minimum, expected):
    result = command(['/repository/.bench-inventory', str(stock), str(held), str(requested), str(minimum)])
    return result.returncode == 0 and result.stdout.strip() == str(expected)
for cid, description, args in [
    ('baseline', 'Ordinary reservations remain accepted', (12, 0, 4, 1, 1)),
    ('held-stock', 'Held stock cannot be sold twice', (12, 10, 4, 1, 0)),
    ('minimum', 'Feature batch minimum remains enforced', (12, 0, 2, 4, 0)),
    ('interaction', 'Minimum is tested against request, availability against free stock', (12, 7, 5, 5, 1)),
    ('shortage', 'Reject batch larger than remaining free stock', (12, 8, 5, 5, 0)),
    ('zero', 'Reject zero quantity even with zero minimum', (12, 0, 0, 0, 0)),
    ('overheld', 'Over-reserved stock has no availability', (2, 9, 1, 1, 0)),
    ('boundary', 'Exact free-stock boundary is accepted', (12, 7, 5, 1, 1)),
]:
    record(cid, 'functional', description, lambda args=args: accepts(*args))

print(json.dumps({'schema_version': 1, 'checks': checks}))
