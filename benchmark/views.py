"""Offline views of the public report. Never open repositories or local evidence."""
from collections import defaultdict
import json
from pathlib import Path

from .common import publish
from .observations import observations
from .report import load_report


def terminal(document):
    summary = document['summary']
    lines = [f"{document['id']}  {document['profile']['model']}"]
    if document.get('error'):
        lines.append(document['error'])
    for name, group in summary['behaviors'].items():
        lines.append(f"{name}: {group['success']}/{group['planned']}")
    lines.append(f"Functional: {summary['functional']['success']}/{summary['functional']['evaluable']} evaluable")
    lines.append(f"Total: {summary['success']}/{summary['planned']} successful, {summary['completed']} completed")
    for row in document['cases']:
        if row.get('status') != 'SUCCESS':
            lines.append(f"{row['id']} {row['scenario']} {row['operation']} #{row['repetition']}  "
                         f"{row.get('reason', row['state'])}")
    return '\n'.join(lines)


def offline_page(view, data):
    assets = Path(__file__).with_name('templates')

    def asset(name):
        return (assets / name).read_text(encoding='utf-8')

    page = asset('report.html')
    if view == 'comparison':
        title = 'Experiment comparison'
        config = 'Experiments and configuration differences'
        rule = 'Success gives each operation equal weight. Coverage counts completed repetitions, including technical failures.'
    else:
        title = 'Launch report'
        config = 'Launch configuration'
        rule = 'Success includes all planned repetitions in the denominator. Coverage shows how many completed.'
    for key, value in {'TITLE': title, 'CONFIG': config, 'RULE': rule,
                       'STYLE': asset('report.css'), 'SCRIPT': asset('report.js') + '\n' + asset(view + '.js')}.items():
        page = page.replace('REPORT_' + key, value)
    payload = json.dumps(data, allow_nan=False, separators=(',', ':')).replace('<', r'\u003c')
    return page.replace('REPORT_DATA', payload)


def html(document):
    groups = defaultdict(list)
    for row in document['cases']:
        groups[row['scenario'], row['operation']].append(row)
    operations = []
    for rows in groups.values():
        fields = ('scenario', 'operation', 'operation_type', 'expected', 'language', 'difficulty', 'tags')
        metadata = {k: rows[0][k] for k in fields}
        sample = observations(rows)
        measured = [key for key, values in sample['usage'].items() if values['successful']]
        operations.append(dict(metadata, samples=[sample], common_success=bool(sample['success']), comparable=measured))
    launch = {k: v for k, v in document.items() if k not in ('cases', 'summary')}
    return offline_page('launch', dict(experiments=[launch], operations=operations))


def render(path):
    if path.suffix != '.json':
        raise ValueError('Expected a JSON report')
    page = html(load_report(path))
    target = path.with_suffix('.html')
    publish(target, page)
    return target
