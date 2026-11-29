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
import ast
import sys
sys.path.insert(0, '/repository')
def syntax():
    for path in Path('.').glob('*.py'):
        ast.parse(path.read_text())
    return True
record('syntax', 'validity', 'Billing modules parse', syntax)
def invoice(lines, expected, **kwargs):
    result = command(['python3', '-c', 'import json,sys; from checkout import checkout; d=json.loads(sys.argv[1]); print(checkout(d["lines"], **d["options"]))', json.dumps({'lines': lines, 'options': kwargs})])
    return result.returncode == 0 and result.stdout.strip() == expected
record('baseline', 'functional', 'Existing checkout formatting survives', lambda: invoice([['2.50', 2]], '5.00'))
record('decimal-rounding', 'functional', 'Half cents use decimal half-up rounding', lambda: invoice([['1.005', 1]], '1.01'))
record('quantity', 'functional', 'Negative quantities do not create credits', lambda: invoice([['5.00', -2]], '0.00'))
record('coupon', 'functional', 'First feature commit preserves coupons', lambda: invoice([['3.00', 2]], '4.00', coupon='2'))
record('shipping', 'functional', 'Second feature commit preserves shipping', lambda: invoice([['3.00', 2]], '7.50', shipping='1.50'))
record('interaction', 'functional', 'Oversized coupon cannot erase shipping', lambda: invoice([['1.005', 1]], '2.35', coupon='20', shipping='2.345'))
record('empty', 'functional', 'Shipping remains payable on an empty basket', lambda: invoice([], '3.00', coupon='4', shipping='3'))
record('migrated-api', 'functional', 'Migrated subtotal API remains usable', lambda: command(['python3', '-c', 'from invoice import subtotal; print(subtotal([("1.005", 1)]))']).stdout.strip() == '1.01')

def alert_config():
    values = dict(line.split('=', 1) for line in Path('ops/alerts.ini').read_text().splitlines() if '=' in line)
    return values.get('threshold') == '15' and values.get('shipping_alert') == 'true'
record('operations-config', 'functional', 'Upstream alert threshold and feature shipping alert are both retained', alert_config)
print(json.dumps({'schema_version': 1, 'checks': checks}))
