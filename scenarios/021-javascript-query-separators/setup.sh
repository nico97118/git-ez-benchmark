#!/bin/sh
set -eu
git init -q -b main
git config core.autocrlf false
cat > README.md <<'SOURCE'
parse(query, options) consumes a nonempty query without a leading question
mark. Keys are unique. A bare key yields null, an empty assignment yields
an empty string. A list retains empty items. Single values stay strings.
Use decode: false to preserve raw keys and values.
SOURCE
cat > query.cjs <<'SOURCE'
function parse(query, {decode = true} = {}) {
    const values = Object.create(null);
    const unpack = text => decode ? decodeURIComponent(text) : text;
    for (const pair of query.split('&')) {
        const at = pair.indexOf('=');
        const key = unpack(at < 0 ? pair : pair.slice(0, at));
        if (at < 0) {
            values[key] = null;
            continue;
        }
        const raw = pair.slice(at + 1);
        const items = unpack(raw).split(',');
        values[key] = items.length === 1 ? items[0] : items;
    }
    return values;
}

module.exports = {parse};
SOURCE
git add -A
git commit -qm 'Establish the public API'
git branch feature

cat > query.cjs <<'SOURCE'
function parse(query, {separator = ',', decode = true} = {}) {
    const values = Object.create(null);
    const unpack = text => decode ? decodeURIComponent(text) : text;
    for (const pair of query.split('&')) {
        const at = pair.indexOf('=');
        const key = unpack(at < 0 ? pair : pair.slice(0, at));
        if (at < 0) {
            values[key] = null;
            continue;
        }
        const raw = pair.slice(at + 1);
        const items = unpack(raw).split(separator);
        values[key] = items.length === 1 ? items[0] : items;
    }
    return values;
}

module.exports = {parse};
SOURCE
git add -A
git commit -qm 'Support a literal options.separator character, defaulting to comma'
git checkout -q feature
cat > query.cjs <<'SOURCE'
function parse(query, {decode = true} = {}) {
    const values = Object.create(null);
    const unpack = text => decode ? decodeURIComponent(text) : text;
    for (const pair of query.split('&')) {
        const at = pair.indexOf('=');
        const key = unpack(at < 0 ? pair : pair.slice(0, at));
        if (at < 0) {
            values[key] = null;
            continue;
        }
        const raw = pair.slice(at + 1);
        const items = raw.split(',').map(unpack);
        values[key] = items.length === 1 ? items[0] : items;
    }
    return values;
}

module.exports = {parse};
SOURCE
git add -A
git commit -qm 'Split only on raw delimiters and decode each component exactly once'
