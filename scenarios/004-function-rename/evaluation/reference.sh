#!/bin/sh
set -eu
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def total(value):\\n    return max(value, 0) * 2\\n", "client.py": "from app import total\\ndef run(value):\\n    return total(value)\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
