#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('inventory.c')
text = p.read_text()
old = 'stock > held ? stock - held : 0'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, 'stock'))
PYTHON
git add -A
git commit -qm "Negative control: ignore-held"
