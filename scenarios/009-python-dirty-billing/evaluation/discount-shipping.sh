#!/bin/sh
set -eu
python3 - <<'PYTHON'
from pathlib import Path
p = Path('invoice.py')
text = p.read_text()
old = 'subtotal(lines) - Decimal(str(coupon))) + Decimal(str(shipping))'
assert old in text, "Negative control no longer applies"
p.write_text(text.replace(old, 'subtotal(lines) + Decimal(str(shipping)) - Decimal(str(coupon)))'))
PYTHON
git add -A
git commit -qm "Negative control: discount-shipping"
