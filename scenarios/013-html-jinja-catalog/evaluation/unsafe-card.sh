#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('templates/components/card.html')
text = p.read_text()
old = '{{ product.name }}'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, '{{ product.name|safe }}'))
PYTHON
git add -A
git commit -qm 'Negative control: unsafe-card'
