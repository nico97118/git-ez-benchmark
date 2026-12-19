#!/bin/sh
set -eu
git restore --source=HEAD^2 --worktree -- more_itertools/tests/test_more.py
git commit -qam 'Negative control: lose the run-length tests'
