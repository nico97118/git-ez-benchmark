#!/bin/sh
set -eu
git restore --source=HEAD^1 --worktree -- encode_test.go
git commit -qam 'Negative control: drop the incoming nil regression'
