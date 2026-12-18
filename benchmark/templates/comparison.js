'use strict'
const $ = id => document.getElementById(id)
const data = JSON.parse($('data').textContent)
const {experiments, operations} = data
const names = experiments.map(e => e.id)
const unique = items => [...new Set(items)].sort()
const sum = numbers => numbers.reduce((a,b) => a+b, 0)
const avg = numbers => sum(numbers)/numbers.length
const fmt = n => n == null ? '—' : Number(n.toFixed(3)).toString()
const pct = n => (100*n).toFixed(1)+'%'
const pretty = obj => JSON.stringify(obj, null, 2)
function add(parent, tag, text) {
  const el = document.createElement(tag)
  if (text != null) el.textContent = text
  parent.append(el)
  return el
}
function table(parent, headers, rows) {
  const div = add(parent,'div')
  div.className = 'scroll'
  const t = add(div,'table')
  const head = add(add(t,'thead'),'tr')
  headers.forEach(h => add(head,'th',h))
  const body = add(t,'tbody')
  for (const cells of rows) {
    const tr = add(body,'tr')
    for (const cell of cells) {
      const td = add(tr,'td')
      if (cell instanceof Node) td.append(cell)
      else td.textContent = cell ?? '—'
    }
  }
  return t
}
function filter(parent, title, values, update) {
  const select = add(add($(parent),'label',title),'select')
  select.add(new Option('All',''))
  for (const v of unique(values)) select.add(new Option(v,v))
  select.onchange = update
  return select
}
const label = op => op.scenario+' / '+op.operation
$('overview').textContent = names.length+' experiments · '+operations.length+' common operations · '+data.excluded.length+' excluded'
add($('configs'),'p','Classification from '+data.classification+'. Reevaluations inherit resolution usage from their source. A changed digest does not identify which setting changed.')
const titles = {
  true_resolution:'Conflict resolved', true_abstention:'Correct abstention', SUCCESS:'Clean integration',
  false_abstention:'Unnecessary abstention', unsafe_resolution:'Unsafe resolution',
  FUNCTIONAL_FAILURE:'Functional failure', RESOLUTION_FAILED:'Resolution failed'
}
function human(value) {
  const text = value.replaceAll('_',' ').toLowerCase()
  return Object.hasOwn(titles,value) ? titles[value] : text.charAt(0).toUpperCase()+text.slice(1)
}
function tone(reason) {
  if (['true_resolution','true_abstention','SUCCESS'].includes(reason)) return 'good'
  if (['unsafe_resolution','FUNCTIONAL_FAILURE','RESOLUTION_FAILED','false_abstention'].includes(reason)) return 'bad'
  return 'incident'
}
function field(value) {
  if (value == null) return '—'
  if (!/^[a-f0-9]{64}$/i.test(value)) return String(value)
  const detail = document.createElement('details')
  detail.className = 'digest'
  add(detail,'summary',value.slice(0,10)+'…')
  add(detail,'code',value)
  return detail
}
function configurations() {
  const fields = [
    ['Model', e => e.profile.model], ['Provider', e => e.profile.provider],
    ['Profile', e => e.profile.name], ['Type', e => human(e.kind)],
    ['Source', e => e.source], ['Created', e => e.created.replace('T',' ').replace(/(Z|\+00:00)$/, ' UTC')],
    ['Git-ez', e => e.binary.version], ['Binary SHA-256', e => e.binary.sha256],
    ['Network', e => e.network], ['Timeout override', e => e.timeout_override == null ? '—' : e.timeout_override+' s'],
    ['Settings', e => e.settings_digest], ['Endpoint', e => e.endpoint_digest],
    ['Audit contract', e => e.audit_contract], ['Evaluation', e => e.evaluation_revision],
    ['Execution contract', e => e.execution_contract]
  ]
  const shared = [], distinct = []
  for (const [title, read] of fields) {
    const values = experiments.map(read)
    if (values.every(v => v === undefined)) continue
    if (new Set(values).size === 1) shared.push([title,field(values[0])])
    else distinct.push([title,...values.map(field)])
  }
  if (distinct.length) table($('configs'),['Differences',...names],distinct)
  if (shared.length) {
    const panel = add($('configs'),'details')
    add(panel,'summary','Shared settings · '+shared.length)
    table(panel,['Field','All experiments'],shared)
  }
}
function verdictBar(s, label, n, color) {
  const cell = document.createElement('div')
  cell.className = 'bar '+color
  const meter = add(cell,'meter')
  meter.max = s.completed
  meter.value = n
  meter.setAttribute('aria-label',label+' · '+s.name)
  add(cell,'b',n)
  add(cell,'small',pct(n/s.completed))
  return cell
}

function verdictChart(stats) {
  add($('results'),'h3','Observed verdicts')
  add($('results'),'p','Each completed repetition counts once. Expand a category to see its breakdown, also as a share of all completed repetitions.')
  const chart = table($('results'), ['Verdict', ...stats.map(s => s.name+' · '+s.completed)], [])
  chart.className = 'verdicts'
  for (const [group, color] of [['Success','good'], ['Failure','bad']]) {
    const body = chart.createTBody()
    const heading = add(body,'tr')
    const title = add(heading,'td')
    const counts = stats.map(s => s.verdicts[group])
    const keys = unique(counts.flatMap(map => [...map.keys()]))
    const total = key => sum(counts.map(map => map.get(key) || 0))
    counts.forEach((map,i) => {
      add(heading,'td').append(verdictBar(stats[i], group, sum([...map.values()]), color))
    })
    if (!keys.length) {
      title.textContent = group
      continue
    }
    const toggle = add(title,'button',group)
    toggle.setAttribute('aria-expanded','false')
    for (const key of keys.sort((a,b) => total(b)-total(a))) {
      const row = add(body,'tr')
      row.hidden = true
      add(row,'td',human(key))
      counts.forEach((map,i) => {
        add(row,'td').append(verdictBar(stats[i],human(key),map.get(key) || 0,tone(key)))
      })
    }
    toggle.onclick = () => {
      const open = toggle.getAttribute('aria-expanded') === 'true'
      toggle.setAttribute('aria-expanded',String(!open))
      for (const row of [...body.rows].slice(1)) row.hidden = open
    }
  }
}

configurations()
table($('excluded'),['Operation',...names],data.excluded.map(op => [label(op),...op.reasons]))
const criteria = Object.entries({difficulty:'Difficulty',language:'Language',operation_type:'Git operation',tags:'Tag',expected:'Expected behavior'})
  .map(([k,title]) => [k,filter('scope',title,operations.flatMap(op => op[k]),render)])
const flags = filter('investigate','Finding',['divergent','convergent',...operations.flatMap(op=>op.flags)],matrix)
const diagnostic = filter('investigate', 'Diagnostic',
  operations.flatMap(op => checkNames(op).map(key => diagnosticLabel(op,key))), matrix)
let selected

function scopeMatches(op) {
  return criteria.every(([key, select]) => {
    const values = [op[key]].flat().map(String)
    return !select.value || values.includes(select.value)
  })
}

function checkNames(op) {
  return op.samples.flatMap(sample => Object.values(sample.diagnostics).flatMap(Object.keys))
}

function diagnosticLabel(op, check) {
  return op.scenario + ' · ' + check
}

function investigationMatches(op) {
  const finding = op.divergent ? 'divergent' : 'convergent'
  if (flags.value && flags.value !== finding && !op.flags.includes(flags.value)) return false
  return !diagnostic.value || checkNames(op).some(key => diagnosticLabel(op, key) === diagnostic.value)
}

// Eligibility and verdicts are fixed by Python. Only aggregate the selected rows.
function rate(samples) {
  return avg(samples.map(s => s.success / s.completed))
}

function verdictTotals(samples) {
  const groups = {Success:new Map(), Failure:new Map()}
  for (const sample of samples) {
    for (const row of sample.repetitions) {
      if (row.state !== 'completed') continue
      const counts = row.status === 'SUCCESS' ? groups.Success : groups.Failure
      counts.set(row.reason, (counts.get(row.reason) || 0) + 1)
    }
  }
  return groups
}

function aggregateUsage(ops, index, key) {
  const all = ops.map(op => op.samples[index].usage[key])
  const total = field => sum(all.map(u => u[field] ?? 0))
  const eligible = ops.filter(op => op.comparable.includes(key)).map(op => op.samples[index])
  const measured = eligible.map(s => s.usage[key].successful)
  const values = measured.map(m => m.mean).sort((a,b) => a-b)
  const n = values.length
  const middle = Math.floor(n / 2)
  return {
    total: total('n') ? total('total') : null,
    measured: total('n'),
    partial: total('partial_n') ? total('partial') : null,
    partialCount: total('partial_n'),
    operations: n,
    mean: n ? avg(values) : null,
    median: n ? (values[middle] + values[Math.floor((n-1)/2)]) / 2 : null,
    p95: values[Math.ceil(.95*n)-1],
    measuredSuccesses: sum(measured.map(m => m.n)),
    successes: sum(eligible.map(s => s.success))
  }
}

function aggregate(ops, index) {
  const samples = ops.map(op => op.samples[index])
  const behaviors = unique(ops.map(op => op.expected))
  const metrics = Object.keys(data.summary[index].usage)
  return {
    name: names[index],
    model: experiments[index].profile.model,
    success: rate(samples),
    completed: sum(samples.map(s => s.completed)),
    planned: sum(samples.map(s => s.planned)),
    behaviors: behaviors.map(b => rate(samples.filter((_,i) => ops[i].expected === b))),
    verdicts: verdictTotals(samples),
    usage: Object.fromEntries(metrics.map(key => [key, aggregateUsage(ops, index, key)]))
  }
}

function usageRow(stats, key, common) {
  const u = stats.usage[key]
  const partial = u.partialCount ? fmt(u.partial)+' (n='+u.partialCount+')' : '—'
  return [key, stats.name, fmt(u.total), u.measured+'/'+stats.completed, partial,
          fmt(u.mean), fmt(u.median), fmt(u.p95), u.operations+'/'+common,
          u.measuredSuccesses+'/'+u.successes]
}

function usageOverview(stats, ops, common) {
  const parent = $('results')
  add(parent,'h3','Average usage per successful operation')
  if (!common) {
    add(parent,'p','No operation succeeded in every launch within this scope.')
    return
  }
  add(parent,'p','Only successful repetitions count. Each operation has equal weight and needs a complete measurement in every launch.')
  const metrics = [
    ['Wall time', 'wall_seconds', 2, ' s'],
    ['Model calls', 'llm.model_calls', 2, ''],
    ['Input tokens', 'input_tokens', 0, ''],
    ['Output tokens', 'output_tokens', 0, '']
  ]
  const rows = metrics.map(([title,key,decimals,unit]) => {
    const count = stats[0].usage[key].operations
    const coverage = document.createElement('span')
    coverage.className = count === common ? 'good' : 'incident'
    coverage.textContent = count+' of '+common
    const format = new Intl.NumberFormat('en-US', {maximumFractionDigits:decimals})
    const values = stats.map(s => {
      const mean = s.usage[key].mean
      return mean == null ? '—' : format.format(mean)+unit
    })
    return [title, coverage, ...values]
  })
  table(parent, ['Metric','Operations used',...names],rows).className = 'averages'
  const missing = ops.filter(op => op.common_success && metrics.some(([,key]) => !op.comparable.includes(key)))
  if (!missing.length) return
  const panel = add(parent,'details')
  add(panel,'summary','Why do the operation counts differ?')
  for (const op of missing) {
    op.samples.forEach((sample,i) => {
      const absent = metrics.filter(([,key]) => !sample.usage[key].successful)
      if (!absent.length) return
      const fields = absent.map(([title]) => title.toLowerCase()).join(', ')
      add(panel,'p',label(op)+' · '+names[i]+' has no complete measurement for '+fields+' on a successful repetition.')
    })
  }
}

function results(ops, common) {
  const stats = names.map((_,i) => aggregate(ops, i))
  const behaviors = unique(ops.map(op => op.expected))
  table($('results'), ['Launch','Success','Coverage',...behaviors.map(human)],
    stats.map(s => [s.name+'\n'+s.model, pct(s.success), s.completed+'/'+s.planned,
                    ...s.behaviors.map(pct)]))
  verdictChart(stats)
  usageOverview(stats, ops, common)
  const rows = Object.keys(stats[0].usage).flatMap(key => stats.map(s => usageRow(s, key, common)))
  table($('usage'), ['Metric','Launch','Total','Measured','Partial','Mean','Median','P95','Operations','Successes'], rows)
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
function measurement(row, key) {
  const item = row.metrics?.[key]
  if (item?.value == null) return '—'
  return fmt(item.value) + (item.status === 'partial' ? ' (partial)' : '')
}

function repetition(detail, row) {
  const yesNo = value => value == null ? 'Unknown' : value ? 'Yes' : 'No'
  const facts = add(detail, 'dl')
  for (const [label, value] of [
    ['Expected', row.expected], ['Observed', row.observed], ['Verdict', row.status],
    ['Previous verdict', row.previous_status], ['Git integrated', yesNo(row.integrated)],
    ['Functional checks passed', yesNo(row.functional)], ['Audit', row.audit]
  ]) {
    if (value == null) continue
    add(facts, 'dt', label)
    add(facts, 'dd', value === 'SUCCESS' ? 'Success' : human(value))
  }
  if (row.checks?.length) {
    add(detail, 'h3', 'Mandatory checks that did not pass')
    table(detail, ['Category','Check','Status'], row.checks.map(c => [c.category,c.id,c.status]))
  }
  if (row.metrics) {
    const groups = [
      ['Conflicts', 'conflicts', ['encountered','files','resolved_by_llm','unresolved']],
      ['Proposals', 'resolution', ['attempts','accepted_proposals','rejected_proposals','invalid_proposals']],
      ['Revisions', 'resolution', ['automatic_retries','user_requested_revisions','validation_driven_revisions']],
      ['Validation', 'validation', ['executions','passed','failed','interrupted','timed_out']],
      ['Decision validation', 'decision_validation', ['executions','passed','failed','interrupted','timed_out']],
      ['Model', 'llm', ['generation_calls','model_calls','failed_model_calls']],
      ['Tokens', '', ['input_tokens','output_tokens','total_tokens']],
      ['Time (s)', '', ['wall_seconds','git_ez_seconds','model_seconds','evaluation_seconds']]
    ]
    const blocks = add(detail, 'div')
    blocks.className = 'metrics'
    for (const [title, prefix, fields] of groups) {
      const keys = fields.map(field => prefix ? prefix+'.'+field : field)
      if (!keys.some(key => row.metrics[key]?.value != null)) continue
      const section = add(blocks, 'section')
      add(section, 'h3', title)
      fields.forEach((field, i) => {
        const line = add(section, 'div')
        add(line, 'span', human(field).replace('llm','LLM').replace('Git ez','Git-ez'))
        add(line, 'strong', measurement(row, keys[i]))
      })
    }
    if (!blocks.childElementCount) add(detail,'p','No measurements available.')
  }
  const settings = add(detail,'details')
  add(settings,'summary','Execution settings')
  const rows = []
  for (const [key,value] of Object.entries(row.limits || {})) {
    if (value && typeof value === 'object') {
      for (const [k,v] of Object.entries(value)) rows.push([human(key),k,field(v)])
    } else rows.push(['Limits',human(key),field(value)])
  }
  for (const [key,value] of Object.entries(row)) {
    if (key.endsWith('_digest') || key.endsWith('_fingerprint')) rows.push(['Identity',human(key),field(value)])
  }
  table(settings,['Group','Field','Value'],rows)
  const raw = add(detail, 'details')
  add(raw, 'summary', 'Full repetition JSON')
  add(raw, 'pre', pretty(row))
}

const indicators = [
  ['Time (s)', 'wall_seconds'],
  ['Model calls', 'llm.model_calls'],
  ['Tokens in', 'input_tokens'],
  ['Tokens out', 'output_tokens']
]

function inspect(op,target) {
  for (const [i,sample] of op.samples.entries()) {
    const group = add(target,'article')
    const header = add(group,'h3')
    header.className = 'run-line'
    add(header,'span',names[i])
    for (const [label] of indicators) add(header,'span',label)

    for (const row of sample.repetitions) {
      const detail = add(group,'details')
      const summary = add(detail,'summary')
      summary.className = 'run-line'
      const verdict = add(summary,'span')
      const reason = row.state === 'completed' ? row.reason : row.state
      add(verdict,'b','#'+row.repetition)
      add(verdict,'span',human(reason)).className = tone(reason)
      if (row.audit && row.audit !== 'valid') {
        add(verdict,'small','Audit · '+human(row.audit))
      }
      for (const [label,key] of indicators) {
        const cell = add(summary,'span')
        add(cell,'small',label)
        add(cell,'span',measurement(row,key))
      }
      detail.ontoggle = () => {
        if (detail.open && detail.childElementCount === 1) repetition(detail,row)
      }
    }
  }
}

function frequencies(ops) {
  const counts = []
  for (const op of ops) {
    for (const [i,sample] of op.samples.entries()) {
      for (const [reason,checks] of Object.entries(sample.diagnostics)) {
        const failures = sample.verdicts[reason]
        for (const [key,n] of Object.entries(checks)) {
          counts.push([label(op),names[i],reason,key,n,failures,pct(n/failures)])
        }
      }
    }
  }
  if (!counts.length) return
  const panel = add($('matrix'),'details')
  add(panel,'summary','Mandatory check diagnostics by operation')
  add(panel,'p','Share of failures of the same kind for this operation and launch.')
  table(panel,['Operation','Launch','Failure','Category / check / status','Occurrences','Failures','Share'],
        counts.sort((a,b) => b[4]-a[4]))
}

function operationRow(op) {
  const card = add($('matrix'),'section')
  card.className = 'operation'
  const heading = add(card,'div')
  heading.className = 'op-head'
  const button = add(heading,'button',op.scenario+'  /  '+op.operation)
  button.setAttribute('aria-expanded','false')
  button.title = label(op)
  add(heading,'small','L'+op.difficulty+' · '+op.language+' · '+human(op.expected))
  const findings = add(card,'div')
  findings.className = 'findings'
  for (const flag of op.flags) add(findings,'span',human(flag))
  for (const key of op.reclassified) add(findings,'span','Reclassified · '+human(key))
  for (const key of Object.keys(op.differences)) add(findings,'span','Changed · '+human(key))
  const grid = add(card,'div')
  grid.className = 'samples'
  op.samples.forEach((s,i) => {
    const sample = add(grid,'div')
    add(sample,'b',names[i])
    const score = add(sample,'div')
    score.className = 'score'
    add(score,'strong',pct(s.success/s.completed))
    add(score,'span',s.success+'/'+s.completed+' passed')
    if (s.completed !== s.planned) add(sample,'small',s.completed+'/'+s.planned+' completed')
    for (const [reason,n] of Object.entries(s.verdicts)) {
      const line = add(sample,'div')
      line.className = 'outcome '+tone(reason)
      add(line,'span',human(reason))
      add(line,'b',n+'/'+s.completed).title = pct(n/s.completed)
      for (const [key,count] of Object.entries(s.diagnostics[reason] ?? {})) {
        const check = add(sample,'div')
        check.className = 'check'
        const [category,id,status] = key.split(' / ')
        add(check,'span',id+' · '+human(status)).title = category
        add(check,'b',count+'/'+n).title = pct(count/n)
      }
    }
  })
  const target = add(card,'div')
  target.className = 'inspection'
  target.hidden = true
  button.onclick = () => {
    if (!target.childElementCount) inspect(op,target)
    target.hidden = !target.hidden
    button.setAttribute('aria-expanded',String(!target.hidden))
    if (!target.hidden) card.scrollIntoView({block:'start'})
  }
}
function matrix() {
  $('matrix').replaceChildren()

  const rows = selected.filter(investigationMatches)
  $('matches').textContent = rows.length+' matching operations'
  if (!rows.length) return
  frequencies(rows)
  rows.forEach(operationRow)
}
$('reset').onclick = () => {
  document.querySelectorAll('select').forEach(el=>el.value='')
  render()
}
render()
