// Run each probe in a fresh process. Commander may write help or exit early.
const { spawnSync } = require('node:child_process');
const syntax = spawnSync(process.execPath, ['--check', 'index.js'], { encoding: 'utf8', timeout: 4000 });
const checks = [{
    id: 'syntax', description: 'Commander parses as JavaScript', category: 'validity',
    status: syntax.status === 0 ? 'PASS' : 'FAIL',
    diagnostic: syntax.error?.code || syntax.stderr.slice(0, 400),
}];
for (const [id, description] of [
    ['dispatch', 'An optional root action and a wildcard have distinct triggers'],
    ['root', 'An async root action runs once with a missing optional argument'],
    ['child', 'The root waits for a named subcommand and forwards its arguments'],
    ['rejection', 'A rejected action rejects the parse promise'],
    ['help', 'Help takes precedence over default action dispatch'],
    ['options', 'Negated and attached options retain their public behavior'],
    ['tests', 'The combined action test file loads and passes both sets of regressions'],
]) {
    const run = spawnSync(process.execPath, ['/evaluation/probe.cjs', id],
                          { encoding: 'utf8', timeout: 4000 });
    const pass = run.status === 0 && run.stdout.trimEnd().split('\n').pop() === 'PROBE_OK';
    checks.push({ id, description, category: 'functional', status: pass ? 'PASS' : 'FAIL',
                  diagnostic: pass ? '' : (run.error?.code || run.stderr.slice(0, 400) || 'Incomplete probe') });
}
console.log(JSON.stringify({ schema_version: 1, checks }));
