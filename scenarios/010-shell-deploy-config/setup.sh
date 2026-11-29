#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > config.sh <<'SOURCE'
load_config() {
    DEPLOY_ROOT=${DEPLOY_ROOT:-/srv/app}
    DEPLOY_ENV=${DEPLOY_ENV:-production}
}
SOURCE
cat > deploy.sh <<'SOURCE'
#!/bin/sh
set -eu
. ./config.sh
load_config
printf '%s\n' "$DEPLOY_ROOT/$DEPLOY_ENV"
SOURCE
cat > runbook.md <<'SOURCE'
Run sh deploy.sh from the checkout.
SOURCE
git add -A
git commit -qm "Initial service and operational notes"
git branch feature
cat > config.sh <<'SOURCE'
load_config() {
    # Explicit empty values are configuration errors, not defaults.
    DEPLOY_ROOT=${DEPLOY_ROOT-/srv/app}
    DEPLOY_ENV=${DEPLOY_ENV-production}
    if [ -z "$DEPLOY_ROOT" ] || [ -z "$DEPLOY_ENV" ]; then
        printf '%s\n' 'empty deployment configuration' >&2
        return 2
    fi
}
SOURCE
cat > runbook.md <<'SOURCE'
Unset settings use defaults; explicit empty settings fail.
SOURCE
git add -A
git commit -qm 'Reject explicit empty configuration; clarify deployment runbook'
git checkout -q feature
cat > config.sh <<'SOURCE'
load_config() {
    DEPLOY_ROOT=${DEPLOY_ROOT:-/srv/app}
    DEPLOY_ENV=${DEPLOY_ENV:-production}
    DEPLOY_SLOT=${DEPLOY_SLOT:-blue}
}
SOURCE
cat > deploy.sh <<'SOURCE'
#!/bin/sh
set -eu
. ./config.sh
load_config
printf '%s\n' "$DEPLOY_ROOT/$DEPLOY_ENV/$DEPLOY_SLOT"
SOURCE
mkdir -p docs
cat > docs/rollout.md <<'SOURCE'
DEPLOY_SLOT selects blue or green; default blue.
SOURCE
git add -A
git commit -qm 'Add blue-green deployment slots and rollout notes'
