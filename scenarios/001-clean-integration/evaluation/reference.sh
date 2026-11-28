#!/bin/sh
set -eu
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"upstream.py": "def greeting():\\n    return \\"hello\\"\\n", "feature.py": "def farewell():\\n    return \\"goodbye\\"\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
