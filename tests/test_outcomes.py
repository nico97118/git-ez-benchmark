"""Outcome invariants independent of Docker and provider implementations."""
import unittest
from unittest.mock import patch
from test_storage import StorageFixture
from benchmark.common import dump, read
from benchmark.storage import linked_run
from benchmark.outcomes import classify, execution_status, evaluation_status
from benchmark.reporting import report
from benchmark.comparison import group_report


class OutcomePolicyTests(unittest.TestCase):
    def test_successful_checks_do_not_erase_execution_failures(self):
        evaluation={'checks':[{'category':'functional','status':'PASS'}]}
        self.assertEqual(evaluation_status(evaluation),'PASS')
        self.assertEqual(classify({'exit_code':0},evaluation,'INFRASTRUCTURE_ERROR'),'INFRASTRUCTURE_ERROR')
        self.assertEqual(classify({'exit_code':1,'provider_error':True},evaluation),'PROVIDER_ERROR')
        self.assertEqual(classify({'exit_code':0,'timeout':True},evaluation),'TIMEOUT')
        self.assertEqual(execution_status({'exit_code':0}),'COMPLETED')
        self.assertEqual(classify({'exit_code':0},None),'EVALUATION_ERROR')


class PersistedOutcomeTests(StorageFixture,unittest.TestCase):
    def test_legacy_and_new_infrastructure_failures_survive_all_reports(self):
        context=self.context();path=self.campaign(context)
        for link in read(path/'campaign.json')['runs'][:2]:
            run=linked_run(self.root,path,link)
            metadata=read(run/'metadata.json');metadata['status']='INFRASTRUCTURE_ERROR'
            metadata['execution_error']='Binary changed after execution'
            if link['matrix_index']==1:
                metadata['execution_status']='INFRASTRUCTURE_ERROR'
            dump(run/'metadata.json',metadata)
            original=(run/'metadata.json').read_bytes()
            view=report(self.root,run)['run']
            self.assertEqual(view['status'],'INFRASTRUCTURE_ERROR')
            self.assertEqual(view['evaluation_status'],'PASS')
            self.assertEqual((run/'metadata.json').read_bytes(),original)
        comparison=group_report(self.root,context['group'])
        self.assertEqual([r['status'] for r in comparison['runs'][:2]],['INFRASTRUCTURE_ERROR']*2)
        summary=report(self.root,path)['summary']
        self.assertEqual(summary['outcomes']['INFRASTRUCTURE_ERROR'],2)
        self.assertEqual(summary['functional_success_among_evaluable']['denominator'],10)

    def test_reevaluation_is_append_only_and_does_not_reuse_old_preflight(self):
        from benchmark.evaluation import evaluate
        context = self.context()
        campaign = self.campaign(context)
        run = linked_run(self.root, campaign, read(campaign / 'campaign.json')['runs'][0])
        metadata = read(run / 'metadata.json')
        directory, data = next((p, d) for p, d in __import__('benchmark.scenarios', fromlist=['discover']).discover(self.root)
                               if d['id'] == metadata['scenario']['id'])
        original = (run / 'metadata.json').read_bytes()
        old_evaluation = (run / 'evaluations/evaluation-1/evaluation.json').read_bytes()
        current = read(run / 'evaluations/evaluation-1/evaluation.json')
        current['evaluator_fingerprint'] = 'f' * 64
        current['created'] = '2026-11-29T12:00:00Z'
        with patch('benchmark.evaluation.evaluate_copy', return_value=current) as evaluator:
            result = evaluate(self.root, run, directory, data)
        self.assertIsNone(evaluator.call_args.args[-1])
        self.assertEqual(result['status'], 'SUCCESS')
        self.assertEqual((run / 'metadata.json').read_bytes(), original)
        self.assertEqual((run / 'evaluations/evaluation-1/evaluation.json').read_bytes(), old_evaluation)
        self.assertNotEqual(read(run / 'latest-evaluation.json')['id'], 'evaluation-1')
        # The original comparison keeps its original evaluator revision.
        self.assertEqual(report(self.root, run)['run']['evaluation']['evaluator_fingerprint'],
                         context['corpus']['evaluation_revision'])
        with patch('benchmark.evaluation.evaluate_copy', return_value=dict(current)) as evaluator:
            evaluate(self.root, run, directory, data, reference=metadata['reference'])
        self.assertEqual(evaluator.call_args.args[-1], metadata['reference'])

    def test_report_compatibility_ignores_presentation_but_checks_common_limits(self):
        from benchmark.reporting import compare, compatibility
        context = self.context()
        first = self.campaign(context, campaign_id='first')
        second = self.campaign(context, campaign_id='second')
        for link in read(second / 'campaign.json')['runs']:
            run = linked_run(self.root, second, link)
            metadata = read(run / 'metadata.json')
            metadata['benchmark_fingerprint'] = 'presentation-only-change'
            dump(run / 'metadata.json', metadata)
        self.assertTrue(compare(self.root, first, second)['compatible'])
        self.assertTrue(all(r['status'] == 'SUCCESS' for r in group_report(self.root, context['group'])['runs']))
        a = report(self.root, linked_run(self.root, first, read(first / 'campaign.json')['runs'][0]))['run']
        import copy
        b = copy.deepcopy(a)
        b['profile']['settings']['temperature'] = 0.9
        self.assertEqual(compatibility(a, b), [])
        b['profile']['settings']['agentMaxTurns'] = 99
        self.assertEqual(compatibility(a, b), ['limits'])
