#!/bin/sh
set -eu
cat > loader.js <<'SOURCE'
export async function loadMany(ids, load, fallback = null) {
  // One in-flight request per key, without changing caller order.
  const pending = new Map();
  for (const id of ids) {
    if (!pending.has(id)) pending.set(id, Promise.resolve().then(() => load(id)).catch(() => fallback));
  }
  return Promise.all(ids.map(id => pending.get(id)));
}
SOURCE
