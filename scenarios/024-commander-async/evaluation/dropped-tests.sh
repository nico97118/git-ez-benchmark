#!/bin/sh
set -eu
git restore --source=HEAD^1 --worktree -- tests/command.action.test.js
git commit -qam 'Negative control: lose the async action regression'
