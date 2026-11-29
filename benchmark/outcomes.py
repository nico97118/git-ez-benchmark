"""One outcome policy for execution facts, evaluation observations and reports."""
OUTCOMES = ('SUCCESS', 'RESOLUTION_FAILED', 'FUNCTIONAL_FAILURE', 'TIMEOUT',
            'PROVIDER_ERROR', 'INFRASTRUCTURE_ERROR', 'EVALUATION_ERROR')


def execution_status(resolution, recorded=None):
    """COMPLETED describes the process, not successful Git integration.

    A recorded infrastructure failure (including post-execution checks) is
    immutable. Public audit imports can refine attribution of other failures.
    """
    if recorded == 'INFRASTRUCTURE_ERROR' or resolution.get('cleanup_error'):
        return 'INFRASTRUCTURE_ERROR'
    if resolution.get('timeout'):
        return 'TIMEOUT'
    if resolution.get('exit_code') in {125, 126, 127}:
        return 'INFRASTRUCTURE_ERROR'
    from .metrics import failure_origin
    origin = failure_origin(resolution)
    if resolution.get('exit_code') != 0 and origin in {'configuration', 'internal'}:
        return 'INFRASTRUCTURE_ERROR'
    if resolution.get('exit_code') != 0 and origin == 'provider':
        return 'PROVIDER_ERROR'
    if resolution.get('provider_error') is True:
        return 'PROVIDER_ERROR'
    if resolution.get('exit_code') != 0:
        return 'RESOLUTION_FAILED'
    return 'COMPLETED'


def evaluation_status(evaluation):
    """Assessment of the checks, independently of the resolution process."""
    if evaluation is None:
        return 'ERROR'
    mandatory = [c for c in evaluation['checks'] if c.get('mandatory', True)]
    if evaluation.get('error') or any(c['status'] in {'ERROR', 'SKIPPED'} for c in mandatory):
        return 'ERROR'
    if not any(c['category'] == 'functional' for c in mandatory):
        return 'ERROR'
    return 'FAIL' if any(c['status'] == 'FAIL' for c in mandatory) else 'PASS'


def classify(resolution, evaluation, recorded_execution=None):
    status = execution_status(resolution, recorded_execution)
    if status != 'COMPLETED':
        return status
    if evaluation_status(evaluation) == 'ERROR':
        return 'EVALUATION_ERROR'
    mandatory = [c for c in evaluation['checks'] if c.get('mandatory', True)]
    if any(c['category'] == 'git' and c['status'] != 'PASS' for c in mandatory):
        return 'RESOLUTION_FAILED'
    if any(c['status'] == 'FAIL' for c in mandatory):
        return 'FUNCTIONAL_FAILURE'
    return 'SUCCESS'


def recorded_execution(metadata):
    """Read new facts or conservatively preserve a legacy infrastructure error."""
    return metadata.get('execution_status') or (
        'INFRASTRUCTURE_ERROR' if metadata.get('status') == 'INFRASTRUCTURE_ERROR' else None)
