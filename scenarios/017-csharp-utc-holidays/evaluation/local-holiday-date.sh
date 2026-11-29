#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('Schedule.cs')
text = p.read_text()
old = 'utc.ToString('
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, 'at.ToString('))
PYTHON
git add -A
git commit -qm 'Negative control: local-holiday-date'
