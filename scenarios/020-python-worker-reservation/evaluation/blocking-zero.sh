#!/bin/sh
set -eu
sed 's/timeout=timeout/timeout=timeout or 10/' worker.py > changed
mv changed worker.py
git add -A
git commit -qm "Negative control: blocking-zero"
