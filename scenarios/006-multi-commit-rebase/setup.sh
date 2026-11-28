#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def greeting(name):\\n    return \\"Hello \\" + name\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
git add -A
git commit -qm base
git branch feature
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def greeting(name):\\n    return \\"Hello \\" + name.strip().title()\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
git add -A
git commit -qm upstream
git checkout -q feature
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def greeting(name):\\n    return \\"Hi \\" + name\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
git add -A
git commit -qm feature-1
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def greeting(name):\\n    return \\"Hi \\" + name + \\"!\\"\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
git add -A
git commit -qm feature-2
