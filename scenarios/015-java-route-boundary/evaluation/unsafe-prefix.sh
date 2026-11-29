#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('Route.java')
text = p.read_text()
old = 'clean.equals(prefix) || clean.startsWith(prefix + "/")'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, 'clean.startsWith(prefix)'))
PYTHON
git add -A
git commit -qm 'Negative control: unsafe-prefix'
