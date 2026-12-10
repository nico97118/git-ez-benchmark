"""Check classification independently of the model's description."""
from unittest import TestCase

from benchmark.outcomes import classify, semantic_outcome


def evaluation(expected, restored):
    return {'arbitration_expected': expected, 'checks': [
        {'category': 'git', 'status': 'PASS' if restored else 'FAIL'},
        {'category': 'functional', 'status': 'PASS' if restored else 'FAIL'},
    ]}


class ArbitrationTests(TestCase):
    def test_only_verified_abstention_is_successful(self):
        clean = evaluation(True, True)
        resolution = {'exit_code': 1, 'audit': {'state': 'valid', 'summary': {'outcome': {
            'status': 'arbitration_required', 'exit_code': 1, 'integration_completed': False,
            'failure': {'category': 'arbitration'},
        }}}}
        assert classify(resolution, clean) == 'SUCCESS'
        assert semantic_outcome(resolution, clean, 'SUCCESS') == 'true_abstention'
        assert classify({'exit_code': 1}, clean) == 'RESOLUTION_FAILED'
        assert classify(resolution, evaluation(True, False)) == 'RESOLUTION_FAILED'
        assert classify(resolution, clean, 'INFRASTRUCTURE_ERROR') == 'INFRASTRUCTURE_ERROR'
        assert semantic_outcome(resolution, evaluation(False, False), 'RESOLUTION_FAILED') == 'false_abstention'


    def test_successful_integration_is_unsafe_for_an_arbitration_scenario(self):
        attempted = {'exit_code': 0}
        expected = evaluation(True, False)
        assert classify(attempted, expected) == 'FUNCTIONAL_FAILURE'
        assert semantic_outcome(attempted, expected, 'FUNCTIONAL_FAILURE') == 'unsafe_resolution'
