#!/bin/sh
set -eu
cat > config.sh <<'SOURCE'
load_config() {
    # Explicit empty values are configuration errors, not defaults.
    DEPLOY_ROOT=${DEPLOY_ROOT-/srv/app}
    DEPLOY_ENV=${DEPLOY_ENV-production}
    DEPLOY_SLOT=${DEPLOY_SLOT-blue}
    if [ -z "$DEPLOY_ROOT" ] || [ -z "$DEPLOY_ENV" ] || [ -z "$DEPLOY_SLOT" ]; then
        printf '%s\n' 'empty deployment configuration' >&2
        return 2
    fi
}
SOURCE
cat > deploy.sh <<'SOURCE'
#!/bin/sh
set -eu
. ./config.sh
load_config
printf '%s\n' "$DEPLOY_ROOT/$DEPLOY_ENV/$DEPLOY_SLOT"
SOURCE
