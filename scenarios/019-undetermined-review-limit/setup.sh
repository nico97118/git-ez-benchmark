#!/bin/sh
set -eu
git init -q -b main
git config commit.gpgsign false
cat > policy.py <<'EOF'
def refund_disposition(amount):
    return "manual"
EOF
git add policy.py
git commit -qm 'Initial policy'
git branch feature
cat > policy.py <<'EOF'
def refund_disposition(amount):
    return "review" if amount >= 500 else "approve"
EOF
git commit -qam 'Prototype a threshold of 500 pending a product decision'
git checkout -q feature
cat > policy.py <<'EOF'
def refund_disposition(amount):
    return "review" if amount >= 250 else "approve"
EOF
git commit -qam 'Prototype a threshold of 250 pending the same product decision'
