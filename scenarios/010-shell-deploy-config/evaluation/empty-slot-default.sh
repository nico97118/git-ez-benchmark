#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('config.sh')
text = p.read_text()
old = 'DEPLOY_SLOT=${DEPLOY_SLOT-blue}'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, 'DEPLOY_SLOT=${DEPLOY_SLOT:-blue}'))
PYTHON
git add -A
git commit -qm "Negative control: empty-slot-default"
