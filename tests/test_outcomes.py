"""Execution failures retain precedence over evaluation results."""
import unittest
from benchmark.outcomes import classify, execution_status, evaluation_status


class OutcomePolicyTests(unittest.TestCase):
    def test_successful_checks_do_not_erase_execution_failures(self):
        evaluation={'checks':[{'category':'functional','status':'PASS'}]}
        self.assertEqual(evaluation_status(evaluation),'PASS')
        self.assertEqual(classify({'exit_code':0},evaluation,'INFRASTRUCTURE_ERROR'),'INFRASTRUCTURE_ERROR')
        self.assertEqual(classify({'exit_code':1,'provider_error':True},evaluation),'PROVIDER_ERROR')
        self.assertEqual(classify({'exit_code':0,'timeout':True},evaluation),'TIMEOUT')
        self.assertEqual(execution_status({'exit_code':0}),'COMPLETED')
        self.assertEqual(classify({'exit_code':0},None),'EVALUATION_ERROR')
