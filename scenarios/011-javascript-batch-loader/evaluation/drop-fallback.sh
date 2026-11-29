#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('loader.js')
text = p.read_text()
old = '.catch(() => fallback)'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, ''))
PYTHON
git add -A
git commit -qm 'Negative control: drop-fallback'
