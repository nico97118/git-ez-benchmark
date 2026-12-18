#!/bin/sh
set -eu
sed 's/\.map(unpack)/.map(unpack).map(unpack)/' query.cjs > changed
mv changed query.cjs
git add -A
git commit -qm "Negative control: double-decode"
