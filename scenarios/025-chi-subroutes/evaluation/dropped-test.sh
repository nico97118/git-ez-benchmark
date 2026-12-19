#!/bin/sh
set -eu
git restore --source=HEAD^1 --worktree -- middleware/strip_test.go
git commit -qam 'Negative control: dropped-test'
