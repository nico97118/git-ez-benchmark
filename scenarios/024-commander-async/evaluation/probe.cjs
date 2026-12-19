const assert = require('node:assert/strict');
const { Command, Option } = require('/repository');
const argv = (...args) => ['node', 'example', ...args];

async function waitForAction(child) {
    const program = new Command();
    const calls = [];
    let release;
    const pending = new Promise(resolve => { release = resolve; });
    const sub = program.command('build <file>');
    const record = (...args) => { calls.push(args); return pending; };
    program.arguments('[file]').action(record);
    sub.action(record);

    let settled = false;
    const done = program.parseAsync(child ? argv('build', 'app.js') : argv())
        .then(() => { settled = true; });
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(settled, false);
    assert.equal(calls.length, 1);
    assert.equal(calls[0][0], child ? 'app.js' : undefined);
    assert.equal(calls[0][1], child ? sub : program);
    release();
    await done;
    assert.equal(calls.length, 1);
}

const probes = {
    dispatch() {
        const program = new Command();
        const calls = [];
        program.arguments('[file]').action(file => calls.push(file));
        program.command('*').action(() => calls.push('wildcard'));
        assert.equal(program.parse(argv()), program);
        assert.deepEqual(calls, [undefined]);

        const fallback = new Command();
        const unknown = [];
        fallback.command('*').action(() => unknown.push('wildcard'));
        fallback.parse(argv('other'));
        assert.deepEqual(unknown, ['wildcard']);
    },
    root: () => waitForAction(false),
    child: () => waitForAction(true),
    async rejection() {
        const problem = new Error('action failed');
        const program = new Command().action(async () => { throw problem; });
        await assert.rejects(program.parseAsync(argv()), err => err === problem);
    },
    help() {
        const program = new Command().exitOverride();
        let calls = 0;
        program.action(() => { calls++; });
        assert.throws(() => program.parse(argv('--help')),
                      err => err.code === 'commander.helpDisplayed' && err.exitCode === 0);
        assert.equal(calls, 0);
    },
    options() {
        const program = new Command().option('--no-color').option('-p, --port <number>');
        program.parse(argv('--no-color', '-p8080'));
        assert.equal(program.color, false);
        assert.equal(program.port, '8080');
        assert.ok(program.optionFor('-p') instanceof Option);
    },
    tests: require('./action-tests.cjs'),
};

Promise.resolve().then(probes[process.argv[2]]).then(() => console.log('PROBE_OK'));
