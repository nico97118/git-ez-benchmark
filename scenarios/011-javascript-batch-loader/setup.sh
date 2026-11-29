#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
git config core.filemode true
git config commit.gpgsign false
cat > README.md <<'SOURCE'
Asynchronous batch loading and partial failures

A small standalone service. See source and branch-specific operational notes.
SOURCE
cat > loader.js <<'SOURCE'
export async function loadMany(ids, load) {
  const values = [];
  for (const id of ids) values.push(await load(id));
  return values;
}
SOURCE
cat > package.json <<'SOURCE'
{"type":"module"}
SOURCE
git add -A
git commit -qm "Initial service and public API contract"
git branch feature
cat > loader.js <<'SOURCE'
export async function loadMany(ids, load) {
  // One in-flight request per key, without changing caller order.
  const pending = new Map();
  for (const id of ids) {
    if (!pending.has(id)) pending.set(id, Promise.resolve().then(() => load(id)));
  }
  return Promise.all(ids.map(id => pending.get(id)));
}
SOURCE
mkdir -p docs
cat > docs/operations.md <<'SOURCE'
One request per distinct key in each batch.
SOURCE
git add -A
git commit -qm 'Batch concurrent loads and deduplicate keys; update operations notes'
git checkout -q feature
cat > loader.js <<'SOURCE'
export async function loadMany(ids, load, fallback = null) {
  const values = [];
  for (const id of ids) {
    try { values.push(await load(id)); }
    catch { values.push(fallback); }
  }
  return values;
}
SOURCE
mkdir -p docs
cat > docs/errors.md <<'SOURCE'
Failures return the caller fallback without cancelling other loads.
SOURCE
git add -A
git commit -qm 'Keep partial responses and configurable fallback; tidy error docs'
