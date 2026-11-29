#!/bin/sh
set -eu
message=$(git log -1 --format=%s REBASE_HEAD 2>/dev/null || true)
case "$message" in
  'Apply coupons and refresh billing examples')
cat > invoice.py <<'SOURCE'
from decimal import Decimal, ROUND_HALF_UP
from money import cents

def subtotal(lines):
    value = sum((Decimal(str(price)) * max(0, int(quantity)) for price, quantity in lines), Decimal("0"))
    return cents(value)

def total(lines, coupon=0):
    return cents(max(Decimal("0"), subtotal(lines) - Decimal(str(coupon))))
SOURCE
cat > checkout.py <<'SOURCE'
from invoice import total
def checkout(lines, coupon=0):
    return f"{total(lines, coupon):.2f}"
SOURCE
cat > README.md <<'SOURCE'
Billing uses decimal half-up cents and supports coupons.
SOURCE
;;
  *)
cat > invoice.py <<'SOURCE'
from decimal import Decimal, ROUND_HALF_UP
from money import cents

def subtotal(lines):
    value = sum((Decimal(str(price)) * max(0, int(quantity)) for price, quantity in lines), Decimal("0"))
    return cents(value)

def total(lines, coupon=0, shipping=0):
    return cents(max(Decimal("0"), subtotal(lines) - Decimal(str(coupon))) + Decimal(str(shipping)))
SOURCE
cat > checkout.py <<'SOURCE'
from invoice import total
def checkout(lines, coupon=0, shipping=0):
    return f"{total(lines, coupon, shipping):.2f}"
SOURCE
cat > README.md <<'SOURCE'
Billing uses decimal half-up cents and supports coupons.
SOURCE
mkdir -p ops
cat > ops/alerts.ini <<'SOURCE'
threshold=15
shipping_alert=true
SOURCE
;;
esac
