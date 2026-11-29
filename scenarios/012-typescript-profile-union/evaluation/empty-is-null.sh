#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('view.ts')
text = p.read_text()
old = '??'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, '||'))
PYTHON
git add -A
git commit -qm 'Negative control: empty-is-null'
