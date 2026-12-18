const {isDeepStrictEqual} = require('node:util');
const checks = [];

function check(id, description, test, category = 'functional') {
    let passed = false;
    try {
        passed = test();
    } catch {
        // An exception is a failed observation, including malformed output.
    }
    checks.push({id, description, category, status: passed ? 'PASS' : 'FAIL'});
}

let parse;
check('load', 'The public parser loads', () => {
    ({parse} = require('/repository/query.cjs'));
    return typeof parse === 'function';
}, 'validity');

function sample(id, description, query, options, expected) {
    check(id, description, () => isDeepStrictEqual({...parse(query, options)}, expected));
}

sample('empty', 'Distinguish flags, empty fields and embedded equals',
    'flag&empty=&expr=a=b', {}, {flag: null, empty: '', expr: 'a=b'});
sample('comma', 'Encoded commas are part of the item',
    'q=blue%2Cred,white', {}, {q: ['blue,red', 'white']});
sample('custom', 'Respect custom separators and preserve empty members',
    'q=1,2||3|', {separator: '|'}, {q: ['1,2', '', '3', '']});
sample('combined', 'Only literal separators split a list',
    'q=x%7Cy|z&v=a%7Cb', {separator: '|'}, {q: ['x|y', 'z'], v: 'a|b'});
sample('once', 'Decode each key and value exactly once',
    'a%20b=%252C.%26%3D.%2520', {separator: '.'}, {'a b': ['%2C', '&=', '%20']});
sample('raw', 'Raw mode must bypass decoding for keys and values',
    'a%20b=%ZZ;%3B', {separator: ';', decode: false}, {'a%20b': ['%ZZ', '%3B']});
console.log(JSON.stringify({schema_version: 1, checks}));
