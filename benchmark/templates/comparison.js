const denominator = sample => sample.completed
$('overview').textContent = names.length+' experiments · '+operations.length+' common operations · '+data.excluded.length+' excluded'
const classification = names[experiments.findIndex(e => e.id === data.classification)]
add($('configs'),'p','Classification from '+classification+'. Reevaluations inherit resolution usage from their source. A changed digest does not identify which setting changed.')
$('exclusions').hidden = false
table($('excluded'),['Operation',...names],data.excluded.map(op => [label(op),...op.reasons]))
const flags = filter('investigate','Finding',['divergent','convergent',...operations.flatMap(op=>op.flags)],matrix)
$('investigate').prepend(flags.parentElement)
function investigationMatches(op) {
  const finding = op.divergent ? 'divergent' : 'convergent'
  if (flags.value && flags.value !== finding && !op.flags.includes(flags.value)) return false
  return !diagnostic.value || checkNames(op).some(key => diagnosticLabel(op, key) === diagnostic.value)
}

// Eligibility and verdicts are fixed by Python. Only aggregate the selected rows.
function rate(samples) {
  return avg(samples.map(s => s.success / s.completed))
}

function aggregate(ops, index) {
  const samples = ops.map(op => op.samples[index])
  const behaviors = unique(ops.map(op => op.expected))
  return {
    name: names[index],
    success: rate(samples),
    completed: sum(samples.map(s => s.completed)),
    planned: sum(samples.map(s => s.planned)),
    behaviors: behaviors.map(b => rate(samples.filter((_,i) => ops[i].expected === b))),
    verdicts: verdictTotals(samples),
    usage: usageStats(ops,index)
  }
}

function results(ops, common) {
  const stats = names.map((_,i) => aggregate(ops, i))
  const behaviors = unique(ops.map(op => op.expected))
  table($('results'), ['Launch','Success','Coverage',...behaviors.map(human)],
    stats.map(s => [s.name, pct(s.success), s.completed+'/'+s.planned,
                    ...s.behaviors.map(pct)]))
  verdictChart(stats)
  consumption(stats,ops,common)
}

function render() {
  selected = operations.filter(scopeMatches)
  const common = selected.filter(op => op.common_success).length
  const divergent = selected.filter(op => op.divergent).length
  $('count').textContent = selected.length+' / '+operations.length+' operations · '+divergent+' divergent · '+common+' with shared success'
  $('results').replaceChildren()
  $('usage').replaceChildren()
  if (selected.length) results(selected, common)
  else add($('results'),'p','No operations in this scope.')
  matrix()
}

render()
