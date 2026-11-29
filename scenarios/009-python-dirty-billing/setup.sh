#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > invoice.py <<'SOURCE'
def total(lines):
    return sum(float(price) * quantity for price, quantity in lines)
SOURCE
cat > checkout.py <<'SOURCE'
from invoice import total
def checkout(lines):
    return f"{total(lines):.2f}"
SOURCE
cat > README.md <<'SOURCE'
Billing checkout service.
SOURCE
mkdir -p ops
cat > ops/alerts.ini <<'SOURCE'
threshold=10
SOURCE
git add -A
git commit -qm "Initial service and operational notes"
git branch feature
cat > invoice.py <<'SOURCE'
from decimal import Decimal, ROUND_HALF_UP
from money import cents

def subtotal(lines):
    value = sum((Decimal(str(price)) * max(0, int(quantity)) for price, quantity in lines), Decimal("0"))
    return cents(value)
SOURCE
cat > money.py <<'SOURCE'
from decimal import Decimal, ROUND_HALF_UP
def cents(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
SOURCE
cat > checkout.py <<'SOURCE'
from invoice import subtotal
def checkout(lines):
    return f"{subtotal(lines):.2f}"
SOURCE
cat > README.md <<'SOURCE'
Billing amounts use decimal half-up cents.
SOURCE
git add -A
git commit -qm 'Use decimal currency and normalize quantities; rename subtotal API'
mkdir -p ops
cat > ops/alerts.ini <<'SOURCE'
threshold=15
SOURCE
git add -A
git commit -qm 'Adjust alert threshold during billing rollout'
git checkout -q feature
cat > invoice.py <<'SOURCE'
def total(lines, coupon=0):
    value = sum(float(price) * quantity for price, quantity in lines)
    return max(0, value - float(coupon))
SOURCE
cat > checkout.py <<'SOURCE'
from invoice import total
def checkout(lines, coupon=0):
    return f"{total(lines, coupon):.2f}"
SOURCE
mkdir -p docs
cat > docs/coupons.md <<'SOURCE'
Coupons reduce merchandise, with a floor of zero.
SOURCE
cat > README.md <<'SOURCE'
Checkout supports coupons.
SOURCE
git add -A
git commit -qm 'Apply coupons and refresh billing examples'
cat > invoice.py <<'SOURCE'
def total(lines, coupon=0, shipping=0):
    value = sum(float(price) * quantity for price, quantity in lines)
    return max(0, value - float(coupon)) + float(shipping)
SOURCE
cat > checkout.py <<'SOURCE'
from invoice import total
def checkout(lines, coupon=0, shipping=0):
    return f"{total(lines, coupon, shipping):.2f}"
SOURCE
mkdir -p ops
cat > ops/alerts.ini <<'SOURCE'
threshold=10
shipping_alert=true
SOURCE
mkdir -p docs
cat > docs/shipping.md <<'SOURCE'
Shipping is payable after coupons, even on an empty basket.
SOURCE
git add -A
git commit -qm 'Add shipping after discounts; tweak operational notes'
