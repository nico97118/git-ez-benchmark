"""Reserve independent launch directories and guard local evidence paths."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
from .common import identifier, inside


def safe_path(root, relative):
    raw_base = Path(root).absolute() / 'results'
    base = Path(root).resolve() / 'results'
    if base.is_symlink():
        raise ValueError('Results root must not be a symlink')
    candidate = Path(relative)
    if candidate.is_absolute() and raw_base != base and candidate.is_relative_to(raw_base):
        candidate = base / candidate.relative_to(raw_base)
    candidate = candidate if candidate.is_absolute() else base / candidate
    # Check every component before resolving, including a symlink pointing inside.
    if '..' in candidate.parts:
        raise ValueError('Parent traversal is forbidden in result paths')
    try:
        parts = candidate.relative_to(base).parts
    except ValueError as error:
        raise ValueError('Result path escapes results directory') from error
    current = base
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise ValueError('Symlinks are forbidden in result paths')
    return inside(base, candidate)


def allocate(root, prefix):
    path = safe_path(root, identifier(prefix))
    path.mkdir(parents=True)
    return path


def locate(root, name):
    if Path(name).name != str(name) or not name.startswith(('run-', 'evaluation-')):
        raise ValueError('Expected a launch or evaluation ID')
    output = safe_path(root, name)
    if not safe_path(root, output / 'report.json').is_file():
        raise ValueError('No report for ' + name)
    return output


@contextmanager
def exclusive(output):
    # The directory survives every atomic replacement of report.json.
    fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError(f'Launch already active: {output.name}') from error
        yield
    finally:
        os.close(fd)
