"""Exercise the published report in headless Chrome without a server or driver."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from benchmark.campaign import expand
from benchmark.comparison import compare, summary
from benchmark.comparison_view import render
from benchmark.metrics import metric
from benchmark.report import finish, save
from test_comparison import fixture
from test_report import PROFILE, ROOT


# Read displayed cells rather than the JSON payload or internal aggregate objects.
PROBE = """
function snapshot() {
  const cells = selector => Array.from(document.querySelectorAll(selector), row =>
    Array.from(row.cells, cell => cell.textContent))
  return {
    ids: cells('#configs tbody tr').find(row => row[0] === 'Report ID'),
    results: cells('#results .scroll:first-child tbody tr'),
    usage: cells('#usage tbody tr'),
    averages: cells('.averages tbody tr'),
    diagnostics: cells('#matrix details tbody tr'),
    verdicts: Array.from(document.querySelectorAll('.verdicts tbody tr:first-child meter'), m => [m.value,m.max]),
    matches: document.querySelectorAll('#matrix button').length
  }
}
function select(label, value) {
  const control = [...document.querySelectorAll('label')].find(el => el.firstChild.data === label).querySelector('select')
  control.value = value
  control.dispatchEvent(new Event('change'))
}
const initial = snapshot()
const groups = [...document.querySelectorAll('.verdicts button')]
const visible = () => [...document.querySelectorAll('.verdicts tr:not([hidden]) td:first-child')].map(td => td.textContent)
const steps = [visible()]
for (const button of [groups[1], groups[0], groups[1]]) {
  button.click()
  steps.push(visible())
}
document.querySelector('#matrix button').click()
const repetitions = Array.from(document.querySelectorAll('summary.run-line'), el => el.textContent)
select('Difficulty', '2')
const filtered = snapshot()
select('Finding', 'convergent')
const investigated = snapshot()
select('Finding', '')
select('Expected behavior', 'clean')
const empty = snapshot()
document.querySelector('#reset').click()
const reset = snapshot()
const option = [...document.querySelectorAll('#investigate option')].find(o => o.value.startsWith('009-'))
select('Diagnostic', option.value)
const scopedCheck = snapshot()
document.body.textContent = JSON.stringify({initial,filtered,investigated,empty,reset,scopedCheck,repetitions,steps})
"""


@unittest.skipUnless(os.getenv('BENCH_CHROME'), 'Set BENCH_CHROME to run browser parity tests')
class BrowserTests(unittest.TestCase):
    def probe(self, page, probe):
        root = page.parent
        page.write_text(page.read_text().replace('</html>', '<script>'+probe+'</script></html>'))
        output = subprocess.run([os.environ['BENCH_CHROME'], '--headless', '--disable-background-networking',
                                 f'--user-data-dir={root}/profile', '--dump-dom', page.as_uri()],
                                check=True, capture_output=True, text=True, timeout=30)
        return json.loads(output.stdout.split('<body>', 1)[1].split('</body>', 1)[0])

    def test_launch_keeps_unfinished_repetitions_in_the_denominator(self):
        from benchmark import views
        from benchmark.report import new_report

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        plan = expand(ROOT, {'repetitions': 2}, PROFILE, filters={'ids': ['001']})
        doc = new_report('partial', plan)
        probe = """
        const scores = () => Array.from(document.querySelector('#results tbody tr').cells, cell => cell.textContent)
        const initial = scores()
        document.querySelector('#matrix button').click()
        const rows = document.querySelectorAll('summary.run-line').length
        const meters = Array.from(document.querySelectorAll('.verdicts tr:not([hidden]) meter'), m => m.value)
        const control = [...document.querySelectorAll('label')].find(l => l.firstChild.data === 'State').querySelector('select')
        control.value = 'pending'
        control.dispatchEvent(new Event('change'))
        const matches = document.querySelectorAll('#matrix button').length
        const filtered = scores()
        document.body.textContent = JSON.stringify({initial,filtered,rows,meters,matches})
        """
        for started in (False, True):
            if started:
                finish(doc['cases'][0], {'status': 'SUCCESS'})
                doc['cases'][1]['state'] = 'interrupted'
            save(root, doc)
            source = root / 'report.json'
            original = source.read_bytes()
            snapshot = self.probe(views.render(source), probe)
            self.assertEqual(source.read_bytes(), original)
            count = '1/4' if started else '0/4'
            self.assertEqual(snapshot['initial'], ['Overall', '25.0%' if started else '0.0%', count, count])
            self.assertEqual(snapshot['filtered'], snapshot['initial'])
            self.assertEqual(snapshot['rows'], 2)
            self.assertEqual(snapshot['meters'], [1, 0] if started else [])
            self.assertEqual(snapshot['matches'], 1 if started else 2)

    def test_comparison_parity(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        paths = []
        for i in range(2):
            plan = expand(ROOT, {'repetitions': 2+i}, PROFILE, filters={'ids': ['001','003','009']})
            doc = fixture(f'run-{i}', plan)
            doc['profile']['model'] = 'example/shared-model'
            for j, row in enumerate(doc['cases']):
                row['metrics']['wall_seconds'] = metric('complete', j+1)
                if row['scenario'].startswith(('003','009')) and row['repetition'] == 1:
                    check = dict(category='functional', id='interaction', status='SKIPPED')
                    finish(row, dict(status='EVALUATION_ERROR', evaluation={'checks': [check]}))
                elif j == 1:
                    row['audit'] = 'valid'
                    row['metrics']['input_tokens'] = metric('partial', 3)
                elif i or j > 3:
                    row['metrics']['input_tokens'] = metric('complete', 12*j)
            path = root / doc['id']
            save(path, doc)
            paths.append(path / 'report.json')

        result = compare(paths)
        page = root / 'comparison.html'
        render(result, paths, page, False)
        snapshots = self.probe(page, PROBE)
        initial = snapshots['initial']
        self.assertEqual(initial['ids'], ['Report ID', 'run-0', 'run-1'])
        repetitions = snapshots['repetitions']
        self.assertEqual(len(repetitions), 5)
        self.assertIn('Audit · Missing', repetitions[0])
        self.assertNotIn('Audit', repetitions[1])
        self.assertIn('Tokens in3 (partial)', repetitions[1])
        self.assertEqual(initial, snapshots['reset'])
        self.assertEqual(snapshots['steps'], [
            ['Success', 'Failure'],
            ['Success', 'Failure', 'Evaluation error'],
            ['Success', 'Clean integration', 'Failure', 'Evaluation error'],
            ['Success', 'Clean integration', 'Failure'],
        ])
        self.assertTrue(initial['verdicts'])
        for i, stats in enumerate(result['summary']):
            meters = initial['verdicts'][i::len(result['experiments'])]
            self.assertEqual([m[0] for m in meters], [stats['success'], stats['completed']-stats['success']])
            self.assertTrue(all(m[1] == stats['completed'] for m in meters))
        self.assertEqual(snapshots['empty']['results'], [])
        self.assertEqual(snapshots['investigated']['matches'], 0)
        self.assertEqual(snapshots['scopedCheck']['matches'], 2)
        self.assertEqual(snapshots['scopedCheck']['results'], initial['results'])
        self.assertEqual(len(initial['diagnostics']), 8)
        self.assertEqual(len({r[0] for r in initial['diagnostics']}), 4)
        for row in initial['diagnostics']:
            self.assertEqual(row[3:], ['functional / interaction / SKIPPED','1','1','100.0%'])
        subset = [op for op in result['operations'] if op['difficulty'] == 2]
        for name in ('initial', 'filtered', 'investigated'):
            ops = result['operations'] if name == 'initial' else subset
            snapshot = snapshots[name]
            for i in range(len(result['experiments'])):
                expected = summary(ops, i)
                cells = snapshot['results'][i]
                self.assertAlmostEqual(float(cells[1][:-1]), 100*expected['rate'], delta=.051)
                self.assertEqual(cells[2], f"{expected['completed']}/{expected['planned']}")
                for line, key in zip(snapshot['averages'], ['wall_seconds', 'llm.model_calls',
                                                           'input_tokens', 'output_tokens'], strict=True):
                    efficiency = expected['usage'][key]['efficiency']
                    count = efficiency['n'] if efficiency else 0
                    self.assertEqual(line[1], f"{count} of {sum(o['common_success'] for o in ops)}")
                    if not count:
                        self.assertEqual(line[i+2], '—')
                self.assertEqual(cells[0], f"shared-model #{i+1}")
                usage = {row[0]: row for row in snapshot['usage'] if row[1] == cells[0]}
                self.assertEqual(usage.keys(), expected['usage'].keys())
                for key, stats in expected['usage'].items():
                    row = usage[key]
                    eff = stats['efficiency'] or {}
                    self.assertEqual(row[3], f"{stats['n']}/{expected['completed']}")
                    self.assertEqual(row[9], f"{stats['measured_successes']}/{stats['successes']}")
                    self.assertEqual(row[4], f"{stats['partial']} (n={stats['partial_n']})"
                                     if stats['partial_n'] else '—')
                    self.assertEqual(row[8], f"{eff.get('n', 0)}/{sum(o['common_success'] for o in ops)}")
                    for cell, value in zip([row[2], *row[5:8]],
                                           [stats['total'], eff.get('mean'), eff.get('median'), eff.get('p95')]):
                        if value is None:
                            self.assertEqual(cell, '—')
                        else:
                            self.assertAlmostEqual(float(cell), value, delta=.00051)
