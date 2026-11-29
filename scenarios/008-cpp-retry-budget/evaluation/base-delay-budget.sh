#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('retry.cpp')
text = p.read_text()
old = '(long long)elapsed + delay'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, '(long long)elapsed + p.delay_ms'))
PYTHON
git add -A
git commit -qm "Negative control: base-delay-budget"
