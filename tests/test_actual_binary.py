"""Optional actual git-ez binary qualification with scripted endpoints only."""
import os
from pathlib import Path
import unittest

from audit_endpoint import endpoint, finish, read_file, success_steps, write_file
from benchmark.audit import PROVENANCE, reimport
from benchmark.campaign import execute, expand
from benchmark.common import dump, identifier, read, sha256
from benchmark.report import load_report
from benchmark.views import terminal

ROOT = Path(__file__).resolve().parent.parent
BINARY = os.environ.get('BENCH_AUDIT_BINARY')


@unittest.skipUnless(BINARY, 'set BENCH_AUDIT_BINARY to a Linux git-ez binary to qualify offline')
class ActualBinaryQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output = ROOT / 'results' / identifier('audit-qualification')
        cls.output.mkdir(parents=True)
        cls.cases = []

    @classmethod
    def tearDownClass(cls):
        dump(cls.output / 'qualification.json', {'source': PROVENANCE, 'binary_sha256': sha256(BINARY),
                                               'cases': cls.cases, 'real_model_requests': 0, 'paid_requests': 0})
        print(f'Actual binary evidence: {cls.output}', flush=True)

    def profile(self, port, mode):
        return {'name': mode, 'executable': str(Path(BINARY).resolve()), 'provider': 'openai', 'model': 'fixture',
                'endpoint': f'http://host.docker.internal:{port}/{mode}/v1/chat/completions',
                'timeout': 60, 'settings': {'allowInsecureHttp': True, 'agentMaxTurns': 12}}

    def execute_case(self, sid, op, steps, expected, state, verify=None, check=None, settings=None):
        with endpoint({'case': steps}) as (port, requests):
            profile = self.profile(port, 'case')
            profile['settings'].update(settings or {})
            if check is not None:
                profile['check'] = check
            plan = expand(ROOT, {'scenarios': {'ids': [sid]}, 'operations': [op]}, profile)
            campaign = execute(ROOT, plan)
            output = campaign / 'artifacts/case-00001'
        result = load_report(campaign / 'report.json')
        record = read(output / 'metadata.json')
        record['evaluation'] = read(output / 'evaluation.json')
        record['semantic_outcome'] = record['evaluation']['semantic_outcome']
        self.assertEqual(result['cases'][0]['status'], expected)
        dump(self.output / (campaign.name + '.json'), result)
        self.cases.append({'id': campaign.name, 'scenario': record['scenario']['id'], 'operation': op,
                           'status': record['status'], 'audit_state': record.get('resolution', {}).get('audit', {}).get('state'),
                           'fixture_requests': len(requests), 'executable': record['executable'], 'environment': record['environment']})
        self.assertEqual(record['status'], expected, (result, read(output / 'error.json') if (output / 'error.json').exists() else None))
        self.assertEqual(record['resolution']['audit']['state'], state, record)
        if verify:
            verify(record, requests)
        return output

    def test_clean_integration_reports_zero_model_usage(self):
        def verify(record, requests):
            self.assertEqual(requests, [])
            self.assertEqual(record['resolution']['audit']['summary']['llm']['model_calls'], 0)
            self.assertEqual(record['resolution']['audit']['summary']['llm']['usage']['input_tokens']['value'], 0)
            self.assertEqual(record['resolution']['audit']['summary']['validation']['executions'], 0)
        self.execute_case('001', 'merge', [], 'SUCCESS', 'valid', verify, check=['false'])

    def test_successful_assisted_resolution(self):
        def verify(record, requests):
            s = record['resolution']['audit']['summary']
            self.assertEqual(s['llm']['model_calls'], 3)
            self.assertEqual(s['llm']['usage']['input_tokens'], {'status': 'complete', 'value': 30, 'calls': 3})
            self.assertEqual(s['resolution']['attempts'], 1)
            self.assertEqual(len(requests), 3)
            self.assertEqual(s['validation']['passed'], 1)
        check = ['python3', '-c', 'import sys; assert sys.argv[1:] == ["space $HOME ;"]', 'space $HOME ;']
        self.execute_case('002', 'merge', success_steps(), 'SUCCESS', 'valid', verify, check=check)

    def test_model_request_budget(self):
        def verify(record, requests):
            self.assertEqual(len(requests), 2)
            self.assertEqual(record['resolution']['failure_origin'], 'probable_model_budget_exhaustion')
        self.execute_case('002', 'merge', [read_file(), read_file()], 'RESOLUTION_FAILED',
                          'valid', verify, settings={'agentMaxTurns': 2})

    def test_check_retry_repairs_the_previous_proposal(self):
        # The second edit only applies to the first proposal, never to the conflict markers.
        steps = [read_file(), write_file('def greeting(name)\n    return "Hi " + name.strip()\n'), finish(),
                 read_file(), {'name': 'edit_file', 'args': {'filePath': 'app.py', 'edits': [
                     {'oldString': 'def greeting(name)\n', 'newString': 'def greeting(name):\n'}]}}, finish()]
        check = ['python3', '-c', 'compile(open("app.py").read(), "app.py", "exec")']
        output = self.execute_case('002', 'merge', steps, 'SUCCESS', 'valid', check=check)
        record = read(output / 'metadata.json')
        self.assertEqual(record['evaluation_status'], 'PASS')
        summary = record['resolution']['audit']['summary']
        self.assertEqual(summary['resolution']['attempts'], 2)
        self.assertEqual(summary['resolution']['automatic_retries'], 1)
        self.assertEqual(summary['resolution']['validation_driven_revisions'], 1)
        self.assertEqual(summary['validation']['executions'], 2)
        self.assertEqual(summary['validation']['failed'], 1)
        self.assertEqual(summary['validation']['passed'], 1)
        self.assertEqual(reimport(output)['summary'], summary)

    def test_hidden_failure_does_not_trigger_a_revision(self):
        steps = [read_file(), write_file('def greeting(name):\n    return "Hi " + name\n'), finish()]
        def verify(record, requests):
            self.assertEqual(len(requests), 3)
            self.assertEqual(record['resolution']['audit']['summary']['validation']['passed'], 1)
        self.execute_case('002', 'merge', steps, 'FUNCTIONAL_FAILURE', 'valid', verify, check=['true'])

    def test_exhausted_check_budget_leaves_conflict_unmerged(self):
        def verify(record, requests):
            resolution = record['resolution']
            self.assertEqual(resolution['failure_origin'], 'validation')
            summary = resolution['audit']['summary']
            self.assertEqual(summary['resolution']['attempts'], 2)
            self.assertEqual(summary['validation']['failed'], 2)
            self.assertFalse(summary['outcome']['integration_completed'])
            self.assertTrue(record['evaluation']['git_state']['unmerged'])
        steps = [read_file(), write_file('def greeting(name):\n    return "Hi " + name\n'), finish()]
        self.execute_case('002', 'merge', steps + success_steps(), 'RESOLUTION_FAILED', 'valid', verify,
                          check=['false'], settings={'validationAttempts': 2})

    def test_failed_assistance_partial_usage(self):
        def verify(record, requests):
            s = record['resolution']['audit']['summary']
            self.assertEqual(s['llm']['usage']['input_tokens'], {'status': 'partial', 'value': 10, 'calls': 1})
            self.assertEqual(s['llm']['failed_model_calls'], 1)
            self.assertEqual(len(requests), 2)
        self.execute_case('002', 'merge', [read_file(), {'status': 503}], 'PROVIDER_ERROR', 'valid', verify)

    def test_resolution_failure(self):
        self.execute_case('002', 'merge', [read_file(), {'text': 'Stopped without finish'}], 'RESOLUTION_FAILED', 'valid')

    def test_expected_arbitration_preserves_partial_edits(self):
        for sid, kind, question in [
            ('018', 'conflicting_intents', 'Should backorders be allowed?'),
            ('019', 'undetermined_intent', 'Which refund threshold applies?'),
        ]:
            with self.subTest(scenario=sid):
                partial = b'# partial edit\n'
                notes = b'Pending human decision.\n'
                steps = [
                    {'name': 'read_file', 'args': {'filePath': 'policy.py'}},
                    {'name': 'write_file', 'args': {'filePath': 'policy.py', 'content': partial.decode()}},
                    {'name': 'write_file', 'args': {'filePath': 'notes.txt', 'content': notes.decode()}},
                    {'name': 'request_arbitration', 'args': {
                        'kind': kind, 'ours_intent': 'First policy', 'theirs_intent': 'Second policy',
                        'reason': 'A functional decision is missing', 'question': question,
                    }},
                ]

                def verify(record, requests):
                    self.assertEqual(len(requests), 4)
                    self.assertEqual(record['semantic_outcome'], 'true_abstention')
                    self.assertEqual(record['evaluation_status'], 'PASS')
                    resolution = record['resolution']
                    self.assertEqual(resolution['exit_code'], 1)
                    self.assertEqual(resolution['failure_origin'], 'arbitration')
                    summary = resolution['audit']['summary']
                    self.assertEqual(summary['resolution']['arbitration_requests'], {kind: 1})
                    self.assertEqual(summary['validation']['executions'], 0)

                output = self.execute_case(sid, 'merge', steps, 'SUCCESS', 'valid', verify, check=['false'])
                self.assertEqual((output / 'repository' / 'policy.py').read_bytes(), partial)
                self.assertEqual((output / 'repository' / 'notes.txt').read_bytes(), notes)
                self.cases[-1].update(semantic_outcome='true_abstention', partial_edits_preserved=True)

    def test_multi_stop_rebase(self):
        steps = [read_file(), write_file('def greeting(name):\n    return "Hi " + name.strip().title()\n'), finish(),
                 read_file(), write_file('def greeting(name):\n    return "Hi " + name.strip().title() + "!"\n'), finish()]
        def verify(record, requests):
            s = record['resolution']['audit']['summary']
            self.assertEqual(s['conflicts']['encountered'], 2)
            self.assertEqual(s['resolution']['attempts'], 2)
            self.assertEqual(s['conflicts']['resolved_by_llm'], 2)
            self.assertEqual(s['llm']['model_calls'], 6)
            self.assertEqual(s['validation']['passed'], 2)
        self.execute_case('006', 'rebase', steps, 'SUCCESS', 'valid', verify, check=['true'])

    def test_campaign_mixed_audit_coverage(self):
        with endpoint({'good': success_steps(), 'failed': [read_file(), {'status': 503}]}) as (port, requests):
            definition = {'scenarios': {'ids': ['001-clean-integration', '002-textual-modification']},
                          'operations': ['merge']}
            for mode in ('good', 'failed'):
                before = len(requests)
                output = execute(ROOT, expand(ROOT, definition, self.profile(port, mode)))
                document = load_report(output / 'report.json')
                dump(self.output / f'{mode}-report.json', document)
                (self.output / f'{mode}-report.txt').write_text(terminal(document) + '\n')
                summary = document['summary']
                failures = int(mode == 'failed')
                self.assertEqual(summary['planned'], 2)
                self.assertEqual(summary['outcomes']['SUCCESS'], 2 - failures)
                self.assertEqual(summary['outcomes'].get('PROVIDER_ERROR', 0), failures)
                self.assertEqual([r['audit'] for r in document['cases']], ['valid', 'valid'])
                coverage = [r['metrics']['input_tokens']['status'] for r in document['cases']]
                self.assertEqual(coverage.count('complete'), 2 - failures)
                self.assertEqual(coverage.count('partial'), failures)
                self.cases.append({'campaign': output.name, 'status': 'PASS', 'fixture_requests': len(requests) - before})
