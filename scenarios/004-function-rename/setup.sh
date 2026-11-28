#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def price(value):\\n    return value * 2\\n", "client.py": "from app import price\\ndef run(value):\\n    return price(value)\\n"}')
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
files = json.loads('{"app.py": "def price(value):\\n    return max(value, 0) * 2\\n"}')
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
files = json.loads('{"app.py": "def total(value):\\n    return value * 2\\n", "client.py": "from app import total\\ndef run(value):\\n    return total(value)\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
git add -A
git commit -qm feature-1
