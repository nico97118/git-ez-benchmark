"""Publish the self-contained comparison without overwriting an input."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def render(result, paths, output, force):
    if output.exists():
        if any(output.samefile(path) for path in paths):
            raise ValueError('Cannot overwrite a source report')
        if not force:
            raise ValueError(f'{output} exists. Choose another path or use --force')
    assets = Path(__file__).with_name('templates')
    template = (assets / 'comparison.html').read_text(encoding='utf-8')
    template = template.replace('REPORT_STYLE', (assets / 'comparison.css').read_text(encoding='utf-8'))
    template = template.replace('REPORT_SCRIPT', (assets / 'comparison.js').read_text(encoding='utf-8'))
    payload = json.dumps(result, allow_nan=False, separators=(',', ':')).replace('<', r'\u003c')
    with NamedTemporaryFile('w', dir=output.parent, delete=False, encoding='utf-8') as temp:
        path = Path(temp.name)
        try:
            temp.write(template.replace('REPORT_DATA', payload))
            temp.close()
            if force:
                path.replace(output)
            else:
                os.link(path, output)  # Atomic no-clobber publication.
        finally:
            path.unlink(missing_ok=True)
