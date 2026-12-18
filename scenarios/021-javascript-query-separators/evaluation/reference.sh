#!/bin/sh
set -eu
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
        const items = raw.split(separator).map(unpack);
        values[key] = items.length === 1 ? items[0] : items;
    }
    return values;
}

module.exports = {parse};
SOURCE
