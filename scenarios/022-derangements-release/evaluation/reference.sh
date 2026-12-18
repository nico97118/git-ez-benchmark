#!/bin/sh
set -eu
# The upstream union driver may have silently modified the implementation.
git restore --source=HEAD --staged --worktree -- more_itertools/more.py more_itertools/more.pyi tests/test_more.py
git apply "$(dirname "$0")/reference.patch"
