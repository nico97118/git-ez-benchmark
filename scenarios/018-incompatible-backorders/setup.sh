#!/bin/sh
set -eu
git init -q -b main
git config commit.gpgsign false
cat > policy.py <<'EOF'
def accept_order(requested, available):
    return False
EOF
git add policy.py
git commit -qm 'Initial policy'
git branch feature
cat > policy.py <<'EOF'
def accept_order(requested, available):
    return requested <= available
EOF
git commit -qam 'Require available stock for every order'
git checkout -q feature
cat > policy.py <<'EOF'
def accept_order(requested, available):
    return True
EOF
git commit -qam 'Allow orders even when stock is exhausted'
