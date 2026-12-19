#!/bin/sh
set -eu
# The incoming test merged cleanly but still uses the old handler signature.
git restore --source=HEAD --worktree -- mux.go middleware/strip.go middleware/strip_test.go
git apply "$(dirname "$0")/reference.patch"
