#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def cost(items):\\n    return sum(items)\\n", "client.py": "from app import cost\\ndef run():\\n    return cost([3, 4])\\n"}')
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
files = json.loads('{"app.py": "def cost(items, *, discount=0):\\n    return max(0, sum(items) - discount)\\n", "client.py": "from app import cost\\ndef run():\\n    return cost([3, 4], discount=2)\\n"}')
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
files = json.loads('{"app.py": "def cost(items):\\n    return sum(price * quantity for price, quantity in items)\\n", "client.py": "from app import cost\\ndef run():\\n    return cost([(3, 2), (4, 1)])\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
git add -A
git commit -qm feature-1
