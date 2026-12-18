"""Model-first comparisons with real persisted records and no model calls."""
import copy
from pathlib import Path
from unittest.mock import patch
import unittest
from test_storage import StorageFixture
from benchmark.common import dump, read
from benchmark.comparison import generate, group_report
from benchmark.reporting import compare
from benchmark.storage import linked_run


class ComparisonTests(StorageFixture, unittest.TestCase):
    def test_pre_v4_campaigns_keep_validation_attempts_in_model_settings(self):
        for i, profile in enumerate(self.profiles.values(), 1):
            profile['check'] = ['make', 'test']
            profile['settings']['validationAttempts'] = i
        with patch('benchmark.contracts.EXECUTION_VERSION', 3):
            context = self.context()
            first = self.campaign(context)
            second = self.campaign(context, campaign_id='campaign-repeat')
        self.assertNotIn('validationAttempts', context['corpus']['cases'][0]['limits']['agent'])
        self.assertEqual(read(first / 'campaign.json')['configurations']['a']['settings']['validationAttempts'], 1)
        self.assertTrue(compare(self.root, first, second)['compatible'])
        runs = group_report(self.root, context['group'])['runs']
        self.assertEqual({row['status'] for row in runs}, {'SUCCESS'})

    def test_models_sharing_openrouter_remain_separate(self):
        context = self.context()
        self.campaign(context, missing=(0,))
        self.campaign(context, campaign_id='campaign-repeat')
        partial = self.campaign(context, partial=True, campaign_id='campaign-debug')
        with patch('benchmark.execution.Docker.run', side_effect=AssertionError('Report must not invoke Docker/model')):
            group, document = generate(self.root, context['group'])
        self.assertEqual(document['model_count'], 2)
        self.assertEqual(document['configuration_count'], 3)
        self.assertEqual(len(document['excluded_campaigns']), 1)
        self.assertEqual(sum(c['summary']['planned'] for c in document['configurations']), 24)
        a = next(c for c in document['configurations'] if c['model']=='vendor/model-a')
        self.assertEqual(a['summary']['missing'], 1)
        self.assertEqual(a['summary']['end_to_end_success']['denominator'], 8)
        self.assertEqual(a['summary']['end_to_end_success']['numerator'], 7)
        self.assertTrue(all(c['summary']['metrics']['cost']['total_available'] is None for c in document['configurations']))
        self.assertEqual(len({c['id'] for c in document['configurations'] if c['model']=='vendor/model-b'}), 2)
        html=(group/'report.html').read_text()
        self.assertIn('vendor/model-a',html);self.assertIn('vendor/model-b',html)
        self.assertIn('OpenRouter',html);self.assertNotIn('https://cdn',html)
        before=(group/'report.html').read_bytes(); data=(group/'report.json').read_bytes()
        generate(self.root,group)
        self.assertEqual(before,(group/'report.html').read_bytes());self.assertEqual(data,(group/'report.json').read_bytes())

    def test_missing_all_runs_is_not_zero_percent_evaluable(self):
        context=self.context();self.campaign(context,missing=range(12))
        group,document=generate(self.root,context['group'])
        self.assertEqual(document['configurations'][0]['summary']['functional_success_among_evaluable']['rate'],None)
        self.assertEqual(document['configurations'][0]['summary']['end_to_end_success']['rate'],0)
        self.assertIn('ND',(group/'report.html').read_text())

    def test_profiles_and_diagnostics_are_html_escaped(self):
        self.profiles['a']['model']='<script>alert("model")</script>'
        context=self.context();path=self.campaign(context)
        run=linked_run(self.root,path,read(path/'campaign.json')['runs'][0])
        e=read(run/'evaluations/evaluation-1/evaluation.json')
        e['checks'][-1].update(status='FAIL',diagnostic='<img src=x onerror=alert(1)>')
        dump(run/'evaluations/evaluation-1/evaluation.json',e)
        group,document=generate(self.root,context['group'])
        html=(group/'report.html').read_text()
        self.assertIn('&lt;script&gt;',html);self.assertNotIn('<script>alert',html)
        self.assertIn('&lt;img src=x',html)

    def test_group_manifest_and_duplicate_links_are_rejected(self):
        context=self.context();path=self.campaign(context)
        c=read(path/'campaign.json'); c['runs'].append(c['runs'][0])
        dump(path/'campaign.json',c)
        with self.assertRaisesRegex(ValueError,'duplicate campaign matrix'):
            group_report(self.root,context['group'])
        c['runs'].pop();dump(path/'campaign.json',c)
        manifest=read(context['group'].parent/'corpus.json'); manifest['cases'][0]['difficulty']=5
        dump(context['group'].parent/'corpus.json',manifest)
        with self.assertRaisesRegex(ValueError,'modified'):
            group_report(self.root,context['group'])

    def test_reference_mismatch_is_infrastructure_not_model_failure(self):
        context=self.context();path=self.campaign(context)
        run=linked_run(self.root,path,read(path/'campaign.json')['runs'][0])
        m=read(run/'metadata.json');m['executable']['sha256']='e'*64;dump(run/'metadata.json',m)
        document=group_report(self.root,context['group'])
        self.assertEqual(document['runs'][0]['status'],'INFRASTRUCTURE_ERROR')
        self.assertTrue(document['runs'][0]['diagnostics'])

    def test_report_schema_rejects_malformed_nested_records(self):
        import jsonschema
        from benchmark.storage import validate
        context = self.context()
        self.campaign(context)
        document = group_report(self.root, context['group'])
        validate(self.root, 'comparison', document)
        invalid = copy.deepcopy(document)
        invalid['configurations'][0]['summary']['planned'] = -1
        with self.assertRaises(jsonschema.ValidationError):
            validate(self.root, 'comparison', invalid)
        invalid = copy.deepcopy(document)
        invalid['runs'][0]['status'] = 'PROBABLY_FINE'
        with self.assertRaises(jsonschema.ValidationError):
            validate(self.root, 'comparison', invalid)

    def test_campaign_comparison_checks_each_run_against_the_group(self):
        from benchmark.reporting import compare
        context = self.context()
        first = self.campaign(context, campaign_id='first')
        second = self.campaign(context, campaign_id='second')
        # Identical drift on both sides is still a violation of the common reference.
        for campaign in (first, second):
            run = linked_run(self.root, campaign, read(campaign / 'campaign.json')['runs'][0])
            metadata = read(run / 'metadata.json')
            metadata['executable']['sha256'] = 'e' * 64
            dump(run / 'metadata.json', metadata)
        result = compare(self.root, first, second)
        self.assertFalse(result['compatible'])
        pair = result['matched_pairs'][0]
        self.assertIn('executable differs from corpus', pair['differences'])
        self.assertEqual(pair['left']['outcomes']['INFRASTRUCTURE_ERROR'], 1)
        self.assertEqual(pair['right']['outcomes']['INFRASTRUCTURE_ERROR'], 1)
