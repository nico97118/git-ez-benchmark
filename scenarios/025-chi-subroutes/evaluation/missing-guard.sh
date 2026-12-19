#!/bin/sh
set -eu
git restore --source=HEAD^1 --worktree -- mux.go
git commit -qam 'Negative control: missing-guard'
