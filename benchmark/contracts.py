"""Versioned behavioral contracts, independent of source formatting and provenance.

Bump EXECUTION_VERSION when preparation, isolation, invocation or observation
semantics change; bump EVALUATION_VERSION when check interpretation changes.
Scenario/test bytes, schemas, images and limits are additionally fingerprinted.
"""
from pathlib import Path
from .common import fingerprint

EXECUTION_VERSION = 1
EVALUATION_VERSION = 1


def evaluation_revision(root):
    from .storage import digest
    return digest({'version': EVALUATION_VERSION,
                   'schema': fingerprint(Path(root) / 'schemas/evaluation.schema.json')})


def initial_identity(state):
    """Git content/state is controlled; the preparing host Git is provenance."""
    return {key: value for key, value in state.items() if key != 'git_version'}
