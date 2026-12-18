"""Versioned behavioral contracts, independent of source formatting and provenance.

Bump EXECUTION_VERSION when preparation, isolation, invocation or observation
semantics change; bump EVALUATION_VERSION when check interpretation changes.
Scenario/test bytes, schemas, images and limits are additionally fingerprinted.
"""
from pathlib import Path
from .common import digest, fingerprint

EXECUTION_VERSION = 4
EVALUATION_VERSION = 3


def evaluation_revision(root):
    return digest({'version': EVALUATION_VERSION,
                   'schema': fingerprint(Path(root) / 'schemas/evaluation.schema.json')})


def initial_identity(state):
    """Git content/state is controlled; the preparing host Git is provenance."""
    return {key: value for key, value in state.items() if key != 'git_version'}


def problem_digest(initial, operation, data):
    return digest([initial_identity(initial), operation, data['expectations']])


def functional_digest(problem, data, tests, image, revision):
    """Only evaluation inputs can change when replaying a saved resolution."""
    env = data.get('environment', {})
    return digest([problem, revision, tests, data['evaluation']['entrypoint'], image.get('id'),
                   data.get('timeouts', {}).get('evaluation', 60),
                   env.get('cpus', 2), env.get('memory', '1g'), env.get('pids', 256)])
