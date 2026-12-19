#!/bin/sh
set -eu
git restore --source=HEAD^1 --worktree -- middleware/strip.go
git commit -qam 'Negative control: global-path'
