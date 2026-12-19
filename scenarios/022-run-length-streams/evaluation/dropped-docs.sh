#!/bin/sh
set -eu
git restore --source=HEAD^1 --worktree -- docs/api.rst
git commit -qam 'Negative control: lose the incoming API documentation'
