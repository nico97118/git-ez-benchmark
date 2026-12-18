"""Publish the self-contained comparison without overwriting an input."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .views import offline_page


def render(result, paths, output, force):
    if output.exists():
        if any(output.samefile(path) for path in paths):
            raise ValueError('Cannot overwrite a source report')
        if not force:
            raise ValueError(f'{output} exists. Choose another path or use --force')
    page = offline_page('comparison', result)
    with NamedTemporaryFile('w', dir=output.parent, delete=False, encoding='utf-8') as temp:
        path = Path(temp.name)
        try:
            temp.write(page)
            temp.close()
            if force:
                path.replace(output)
            else:
                os.link(path, output)  # Atomic no-clobber publication.
        finally:
            path.unlink(missing_ok=True)
