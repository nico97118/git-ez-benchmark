#!/bin/sh
set -eu
# Forwarding only the routing context drops values added by outer middleware.
sed 's/next.ServeHTTP(w, r)/next.ServeHTTP(w, r.WithContext(rctx))/' middleware/strip.go > strip.tmp
mv strip.tmp middleware/strip.go
git commit -qam 'Negative control: discard request metadata during the upstream port'
