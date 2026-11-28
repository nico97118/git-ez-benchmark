#!/bin/sh
set -eu
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def format_items(items):\\n    return \\", \\".join(sorted(x for x in items if x))\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
