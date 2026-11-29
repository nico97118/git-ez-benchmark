#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('settings.php')
text = p.read_text()
old = 'array_key_exists($key, $values)'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, 'isset($values[$key])'))
PYTHON
git add -A
git commit -qm 'Negative control: null-is-missing'
