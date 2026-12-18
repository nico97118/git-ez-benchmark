const launch = experiments[0]
const denominator = sample => sample.planned
const allRows = operations.flatMap(op => op.samples[0].repetitions)
const state = filter('investigate','State',allRows.map(row => row.state),matrix,human)
const reason = filter('investigate','Verdict',allRows.filter(row => row.reason).map(row => row.reason),matrix,human)

document.title = launch.id+' · git-ez'
document.querySelector('h1').textContent = launch.profile.provider+' / '+launch.profile.model
$('overview').textContent = [launch.id, launch.profile.name, timestamp(launch.created),
  launch.source && 'Reevaluated from '+launch.source].filter(Boolean).join(' · ')
if (launch.source) add($('configs'),'p','Resolution usage comes from the original launch. Evaluation time covers this replay.')
if (launch.error) add(document.querySelector('header'),'p',human(launch.error))

function investigationMatches(op) {
  return op.samples[0].repetitions.some(row => {
    if (state.value && state.value !== row.state) return false
    if (reason.value && reason.value !== row.reason) return false
    return !diagnostic.value || row.checks?.some(c =>
      diagnosticLabel(op, [c.category,c.id,c.status].join(' / ')) === diagnostic.value)
  })
}

function score(label, rows) {
  const passed = rows.filter(r => r.status === 'SUCCESS').length
  const completed = rows.filter(r => r.state === 'completed').length
  return [label, pct(passed/rows.length), passed+'/'+rows.length, completed+'/'+rows.length]
}

function render() {
  selected = operations.filter(scopeMatches)
  const samples = selected.map(op => op.samples[0])
  const rows = samples.flatMap(s => s.repetitions)
  const done = rows.filter(r => r.state === 'completed')
  $('count').textContent = selected.length+' / '+operations.length+' operations · '+done.length+'/'+rows.length+' completed'
  $('results').replaceChildren()
  $('usage').replaceChildren()
  if (rows.length) {
    const scores = unique(rows.map(r => r.expected)).map(k => score(human(k), rows.filter(r => r.expected === k)))
    table($('results'), ['Expected','Success','Passed / planned','Coverage'],[score('Overall',rows),...scores])
    const evaluated = done.filter(r => r.functional != null)
    add($('results'),'p','Functional checks passed on '+evaluated.filter(r => r.functional).length+
        ' of '+evaluated.length+' evaluable repetitions.')
    if (done.length) {
      const stats = [{name:launch.id, completed:done.length, verdicts:verdictTotals(samples),
                      usage:usageStats(selected,0)}]
      verdictChart(stats)
      consumption(stats,selected,selected.filter(op => op.common_success).length)
    } else add($('results'),'p','No completed repetitions yet.')
  } else add($('results'),'p','No operations in this scope.')
  matrix()
}

render()
