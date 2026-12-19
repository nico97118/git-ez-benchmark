#!/bin/sh
set -eu
# Starting from a fresh context silently discards the fork's server context.
sed 's/NewRouteContext(mx.parentCtx)/NewRouteContext(context.Background())/' mux.go > mux.tmp
mv mux.tmp mux.go
git commit -qam 'Negative control: lose the fork parent context'
