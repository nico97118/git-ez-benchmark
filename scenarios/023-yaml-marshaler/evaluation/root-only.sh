#!/bin/sh
set -eu
# Protect the public entry point only, leaving recursive calls exposed.
git restore --source=HEAD^1 --worktree -- encode.go
sed '/^func Marshal(in interface{})/a\
	if in == nil { return []byte("null\\n"), nil }
' yaml.go > yaml.tmp
mv yaml.tmp yaml.go
git commit -qam 'Negative control: only protect top-level nil documents'
