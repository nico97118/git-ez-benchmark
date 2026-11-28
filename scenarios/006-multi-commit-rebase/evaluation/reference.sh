#!/bin/sh
set -eu
if [ "$(git show -s --format=%s REBASE_HEAD)" = "feature-1" ]; then
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def greeting(name):\\n    return \\"Hi \\" + name.strip().title()\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
else
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def greeting(name):\\n    return \\"Hi \\" + name.strip().title() + \\"!\\"\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
fi
