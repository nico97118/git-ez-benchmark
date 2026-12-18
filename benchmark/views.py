"""Offline views of the public report. Never open repositories or local evidence."""
from html import escape
from tempfile import NamedTemporaryFile

from .report import load_report


def terminal(document):
    summary = document['summary']
    lines = [f"{document['id']}  {document['profile']['model']}"]
    for name, group in summary['behaviors'].items():
        lines.append(f"{name}: {group['success']}/{group['planned']}")
    lines.append(f"Total: {summary['success']}/{summary['planned']} successful, {summary['completed']} completed")
    for row in document['cases']:
        if row.get('status') != 'SUCCESS':
            lines.append(f"{row['id']} {row['scenario']} {row['operation']} #{row['repetition']}  "
                         f"{row.get('reason', row['state'])}")
    return '\n'.join(lines)


def text(value):
    return '—' if value is None else escape(str(value))


def measure(row, name):
    item = row.get('metrics', {}).get(name, {})
    if item.get('value') is None:
        return '—'
    return text(item['value']) + (' (partial)' if item['status'] == 'partial' else '')


def table(headers, rows):
    head = ''.join(f'<th>{text(label)}</th>' for label in headers)
    body = ''.join('<tr>' + ''.join(f'<td>{cell}</td>' for cell in row) + '</tr>' for row in rows)
    return f'<div><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def html(document):
    summary = document['summary']
    rows = document['cases']
    profile = document['profile']
    scores = [[text(name), group['success'], group['planned']] for name, group in summary['behaviors'].items()]
    scores.append(['Total', summary['success'], summary['planned']])
    details, usage = [], []
    for row in rows:
        label = f"{text(row['scenario'])} / {text(row['operation'])} #{row['repetition']}"
        checks = '<br>'.join(f"{text(c['id'])} ({text(c['status'])})" for c in row.get('checks', []))
        details.append([label, text(row['expected']), text(row.get('observed')),
                        text(row.get('status', row['state'])), text(row.get('reason')),
                        text(row.get('integrated')), checks, text(row.get('audit'))])
        usage.append([label] + [measure(row, key) for key in ('resolution.attempts', 'llm.model_calls',
                                                             'input_tokens', 'output_tokens', 'wall_seconds')])
    issues = ' · '.join(f'{text(k)} × {v}' for k, v in summary['issues'].items())
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>git-ez benchmark · {text(document['id'])}</title>
<style>body{{margin:3vw auto;max-width:1180px;padding:0 2vw;font:16px/1.5 system-ui;color:#182b3b}}
h1,h2{{letter-spacing:-.03em}}h2{{margin-top:2rem}}div{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{padding:.6rem;text-align:left;border-bottom:1px solid #ccd9df;vertical-align:top}}
th{{background:#153952;color:white}}tr:nth-child(even){{background:#f2f7fa}}small{{color:#436175}}</style>
<small>GIT-EZ BENCHMARK · {text(document['id'])} · {text(document['created'])}</small>
<h1>{text(profile['provider'])} / {text(profile['model'])}</h1>
<p>{text(document['kind'])} · {text(profile['name'])} · git-ez {text(document.get('binary', {}).get('version'))}
 · source {text(document.get('source'))}</p>
<h2>Expected behavior</h2>{table(['Behavior','Successful','Planned'], scores)}
<p>{summary['completed']} completed · {summary['planned'] - summary['completed']} outstanding</p>
<p>{text(document.get('error', ''))} {issues}</p>
<h2>Diagnostics</h2>{table(['Case','Expected','Observed','Verdict','Reason','Integrated','Failed checks','Audit'], details)}
<h2>Resolution usage</h2><p>— means unavailable. Partial counts are subtotals. Re-evaluations retain original usage.</p>
{table(['Case','Attempts','Model calls','Input tokens','Output tokens','Seconds'], usage)}</html>"""


def render(path):
    page = html(load_report(path))
    target = path.with_suffix('.html')
    with NamedTemporaryFile('w', dir=target.parent, encoding='utf-8', delete=False) as temp:
        temp.write(page)
    from pathlib import Path
    Path(temp.name).replace(target)
    return target
