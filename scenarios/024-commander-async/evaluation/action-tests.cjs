// Only the assertion and mock operations used by this pinned Jest file.
// No package installation or snapshots are needed for these eleven tests.
const assert = require('node:assert/strict');
const { isDeepStrictEqual } = require('node:util');

module.exports = async function actionTests() {
    const cases = [];
    global.test = (name, body) => cases.push(body);
    global.jest = {
        fn() {
            const calls = [];
            const mock = (...args) => { calls.push(args); };
            mock.calls = calls;
            return mock;
        },
    };
    global.expect = actual => ({
        toBe: expected => assert.equal(actual, expected),
        toEqual: expected => assert.deepEqual(actual, expected),
        toHaveBeenCalledWith(...expected) {
            assert.ok(actual.calls.some(args => isDeepStrictEqual(args, expected)));
        },
        not: { toHaveBeenCalled: () => assert.equal(actual.calls.length, 0) },
    });
    require('/repository/tests/command.action.test.js');
    assert.ok(cases.length >= 11);
    for (const body of cases) await body();
};
