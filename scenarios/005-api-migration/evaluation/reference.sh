#!/bin/sh
set -eu
python3 - <<'FILES'
import json
from pathlib import Path
files = json.loads('{"app.py": "def cost(items, *, discount=0):\\n    return max(0, sum(price * quantity for price, quantity in items) - discount)\\n", "client.py": "from app import cost\\ndef run():\\n    return cost([(3, 2), (4, 1)], discount=2)\\n"}')
for name, text in files.items():
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
FILES
