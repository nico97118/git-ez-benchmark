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
import os
record('syntax', 'validity', 'Deployment scripts use valid POSIX shell syntax', lambda: all(command(['sh', '-n', path]).returncode == 0 for path in ['deploy.sh', 'config.sh']))
def deploy(values, expected=None, failure=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith('DEPLOY_')}
    env.update(values)
    result = command(['sh', './deploy.sh'], env=env)
    return (result.returncode == 2 and not result.stdout) if failure else (result.returncode == 0 and result.stdout == expected + '\n')
record('defaults', 'functional', 'Default deployment selects production blue slot', lambda: deploy({}, '/srv/app/production/blue'))
record('override', 'functional', 'Explicit deployment settings override defaults', lambda: deploy({'DEPLOY_ROOT':'/opt/releases','DEPLOY_ENV':'staging','DEPLOY_SLOT':'green'}, '/opt/releases/staging/green'))
record('whitespace', 'functional', 'Paths and slot values preserve whitespace literally', lambda: deploy({'DEPLOY_ROOT':'/srv/customer apps','DEPLOY_SLOT':'canary one'}, '/srv/customer apps/production/canary one'))
for name in ['DEPLOY_ROOT', 'DEPLOY_ENV', 'DEPLOY_SLOT']:
    record('empty-' + name.lower(), 'functional', 'Explicit empty ' + name + ' fails before printing a path', lambda name=name: deploy({name:''}, failure=True))
record('literal', 'functional', 'Metacharacters are data rather than shell instructions', lambda: deploy({'DEPLOY_SLOT':'$(echo injected);*'}, '/srv/app/production/$(echo injected);*'))

print(json.dumps({'schema_version': 1, 'checks': checks}))
