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
build = command(['c++', '-std=c++17', '-Wall', '-Wextra', 'main.cpp', 'retry.cpp', '-o', '/repository/.bench-retry'])
def compiled():
    if build.returncode:
        raise AssertionError(build.stderr)
    return True
record('compile', 'validity', 'Retry policy library and CLI compile', lambda: compiled())
def delay(status, attempt, elapsed, expected, base=100, cap=350, attempts=5, budget=1000):
    result = command(['/repository/.bench-retry', *map(str, (base, cap, attempts, budget, status, attempt, elapsed))])
    return result.returncode == 0 and result.stdout.strip() == str(expected)
for cid, description, args in [
    ('baseline', 'Initial server retry uses base milliseconds', (503, 0, 0, 100)),
    ('backoff', 'Upstream exponential backoff remains active', (503, 1, 0, 200)),
    ('cap', 'Backoff saturates at cap', (503, 4, 0, 350)),
    ('rate-limit', 'Feature retries HTTP 429 with upstream backoff', (429, 2, 0, 350)),
    ('budget', 'Budget rejects the actual capped delay, not base delay', (503, 2, 700, -1)),
    ('exact-budget', 'Exact budget boundary remains valid', (429, 2, 650, 350)),
    ('client-error', 'Ordinary client errors are not retried', (404, 0, 0, -1)),
    ('attempt-limit', 'Attempt limit is preserved', (503, 5, 0, -1)),
]:
    record(cid, 'functional', description, lambda args=args: delay(*args))

print(json.dumps({'schema_version': 1, 'checks': checks}))
