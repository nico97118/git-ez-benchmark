#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1-}" in
    '') docker build --pull -t git-ez-benchmark:1 docker ;;
    --polyglot)
        # Reuse the installed foundation: its identity is recorded in each run.
        docker image inspect git-ez-benchmark:1 >/dev/null
        docker build -f docker/Dockerfile.polyglot -t git-ez-benchmark:polyglot-1 docker
        ;;
    *) printf 'Usage: %s [--polyglot]\n' "$0" >&2; exit 2 ;;
esac
