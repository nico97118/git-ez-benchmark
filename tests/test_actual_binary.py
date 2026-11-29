"""Optional actual git-ez binary qualification with scripted endpoints only."""
import os
from pathlib import Path
import unittest

from audit_endpoint import endpoint, finish, read_file, success_steps, write_file
from benchmark.audit import PROVENANCE
from benchmark.campaign import execute, expand
from benchmark.common import dump, identifier, read, sha256
from benchmark.execution import run
from benchmark.reporting import report, terminal
from benchmark.scenarios import operation, scenario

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

    def execute_case(self, sid, op, steps, expected, state, verify=None):
        with endpoint({'case': steps}) as (port, requests):
            directory, data = scenario(ROOT, sid)
            output = run(ROOT, directory, data, operation(data, op), self.profile(port, 'case'))
        result = report(ROOT, output)
        record = result['run']
        dump(self.output / (output.name + '.json'), result)
        self.cases.append({'id': output.name, 'scenario': data['id'], 'operation': op,
                           'status': record['status'], 'audit_state': record.get('resolution', {}).get('audit', {}).get('state'),
                           'fixture_requests': len(requests), 'executable': record['executable'], 'environment': record['environment']})
        self.assertEqual(record['status'], expected, (result, read(output / 'error.json') if (output / 'error.json').exists() else None))
        self.assertEqual(record['resolution']['audit']['state'], state, record)
        if verify:
            verify(record, requests)
        return record

    def test_clean_integration_without_audit(self):
        def verify(record, requests):
            self.assertEqual(requests, [])
            self.assertIsNone(record['resolution']['metrics']['input_tokens'])
        self.execute_case('001', 'merge', [], 'SUCCESS', 'missing', verify)

    def test_successful_assisted_resolution(self):
        def verify(record, requests):
            s = record['resolution']['audit']['summary']
            self.assertEqual(s['llm']['model_calls'], 3)
            self.assertEqual(s['llm']['usage']['input_tokens'], {'status': 'complete', 'value': 30, 'calls': 3})
            self.assertEqual(s['resolution']['attempts'], 1)
            self.assertEqual(len(requests), 3)
        self.execute_case('002', 'merge', success_steps(), 'SUCCESS', 'valid', verify)

    def test_failed_assistance_partial_usage(self):
        def verify(record, requests):
            s = record['resolution']['audit']['summary']
            self.assertEqual(s['llm']['usage']['input_tokens'], {'status': 'partial', 'value': 10, 'calls': 1})
            self.assertEqual(s['llm']['failed_model_calls'], 1)
            self.assertEqual(len(requests), 2)
        self.execute_case('002', 'merge', [read_file(), {'status': 503}], 'PROVIDER_ERROR', 'valid', verify)

    def test_resolution_failure(self):
        self.execute_case('002', 'merge', [read_file(), {'text': 'Stopped without finish'}], 'RESOLUTION_FAILED', 'valid')

    def test_multi_stop_rebase(self):
        steps = [read_file(), write_file('def greeting(name):\n    return "Hi " + name.strip().title()\n'), finish(),
                 read_file(), write_file('def greeting(name):\n    return "Hi " + name.strip().title() + "!"\n'), finish()]
        def verify(record, requests):
            s = record['resolution']['audit']['summary']
            self.assertEqual(s['conflicts']['encountered'], 2)
            self.assertEqual(s['resolution']['attempts'], 2)
            self.assertEqual(s['conflicts']['resolved_by_llm'], 2)
            self.assertEqual(s['llm']['model_calls'], 6)
        self.execute_case('006', 'rebase', steps, 'SUCCESS', 'valid', verify)

    def test_campaign_mixed_audit_coverage(self):
        with endpoint({'good': success_steps(), 'failed': [read_file(), {'status': 503}]}) as (port, requests):
            profiles = {mode: self.profile(port, mode) for mode in ['good', 'failed']}
            definition = {'schema_version': 1, 'name': 'offline-audit', 'profiles': ['good', 'failed'], 'repetitions': 1,
                          'scenarios': {'ids': ['001-clean-integration', '002-textual-modification']}, 'operations': ['merge']}
            output = execute(ROOT, definition, profiles, expand(ROOT, definition, profiles))
        document = report(ROOT, output, 'model')
        dump(self.output / 'campaign-report.json', document)
        (self.output / 'campaign-report.txt').write_text(terminal(document) + '\n')
        s = document['summary']
        self.assertEqual(s['planned'], 4)
        self.assertEqual(s['outcomes']['SUCCESS'], 3)
        self.assertEqual(s['outcomes']['PROVIDER_ERROR'], 1)
        self.assertEqual(s['observability']['states']['valid'], 2)
        self.assertEqual(s['observability']['states']['missing'], 2)
        self.assertEqual(s['observability']['metrics']['input_tokens']['coverage'],
                         {'complete': 1, 'partial': 1, 'unavailable': 2, 'not_applicable': 0})
        self.cases.append({'campaign': output.name, 'status': 'PASS', 'fixture_requests': len(requests)})
