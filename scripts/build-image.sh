#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1-}" in
    ''|--ca-bundle)
        context=docker
        if [ "$#" -gt 0 ]; then
            [ "$#" -eq 2 ] || { printf 'Usage: %s --ca-bundle PATH\n' "$0" >&2; exit 2; }
            context=$(mktemp -d)
            trap 'rm -rf "$context"' EXIT HUP INT TERM
            cp docker/Dockerfile "$context/Dockerfile"
            mkdir "$context/certificates"
            python3 - "$2" "$context/certificates" <<'PY'
import pathlib
import re
import ssl
import sys

try:
    bundle = pathlib.Path(sys.argv[1]).read_text(encoding='ascii')
    if 'PRIVATE KEY' in bundle:
        raise ValueError('the CA bundle must not contain private keys')
    certificates = re.findall(
        r'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', bundle, re.S)
    if not certificates:
        raise ValueError('no PEM certificates found')
    # Parse every certificate before sending the build context to Docker.
    for index, certificate in enumerate(certificates):
        ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_verify_locations(cadata=certificate)
        pathlib.Path(sys.argv[2], f'custom-{index}.crt').write_text(certificate + '\n')
except (OSError, ValueError, ssl.SSLError) as error:
    sys.exit(f'Invalid CA bundle: {error}')
PY
        fi
        docker build --pull -t git-ez-benchmark:1 "$context"
        ;;
    --polyglot)
        [ "$#" -eq 1 ] || { printf 'Build the foundation with --ca-bundle first.\n' >&2; exit 2; }
        # Reuse the installed foundation: its identity is recorded in each run.
        docker image inspect git-ez-benchmark:1 >/dev/null
        docker build -f docker/Dockerfile.polyglot -t git-ez-benchmark:polyglot-1 docker
        ;;
    *) printf 'Usage: %s [--ca-bundle PATH | --polyglot]\n' "$0" >&2; exit 2 ;;
esac
