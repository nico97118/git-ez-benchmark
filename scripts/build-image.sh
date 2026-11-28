#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
docker build --pull -t git-ez-benchmark:1 docker
