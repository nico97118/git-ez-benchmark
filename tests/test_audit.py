"""Public contract fixtures and execution-specific ingestion, no model calls."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmark import audit, metrics
from benchmark.common import dump, git, read
from benchmark.evaluation import classify
from benchmark.reporting import aggregate, compatibility, run_record

ROOT = Path(__file__).resolve().parent.parent


def example(name='llm-success'):
    return read(ROOT / 'tests/fixtures/audit' / (name + '.json'))


def envelope(summary=None, **extra):
    summary = summary if summary is not None else example()
    return dict(schema_version=2, execution_summary=summary, **extra)


def observed(summary=None):
    return audit.parse_report(json.dumps(envelope(summary)))


def resolution(summary=None, code=0, **extra):
    return dict(audit=observed(summary), exit_code=code, duration=0.1, **extra)


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / 'repository'
        self.repo.mkdir()
        git(self.repo, 'init', '-b', 'main')
        self.dest = self.root / 'journals'

    def tearDown(self):
        self.temp.cleanup()

    def run_file(self, name=None, summary=None):
        summary = copy.deepcopy(summary or example())
        name = name or summary['execution_id']
        summary['execution_id'] = name
        target = self.repo / '.git/ez/audits' / name / 'report.json'
        dump(target, envelope(summary))
        return target

    def test_public_examples_and_schema_provenance(self):
        for path in (ROOT / 'tests/fixtures/audit').glob('*.json'):
            summary = read(path)
            value = observed(summary)
            self.assertEqual(value['state'], 'valid', (path, value))
            self.assertEqual(value['summary'], summary)
            self.assertEqual(value['outer_schema_version'], 2)
            self.assertEqual(value['summary_schema_version'], 1)
            self.assertEqual(value['provenance'], audit.PROVENANCE)

    def test_missing_incomplete_invalid_unsupported(self):
        before = audit.snapshot(self.repo)
        self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'missing')
        for data, expected in [
            ({'schema_version': 2}, 'invalid'),
            (envelope() | {'schema_version': 2.0}, 'invalid'),
            (envelope() | {'schema_version': 1}, 'unsupported'),
            ({'schema_version': 2, 'execution_summary': None}, 'invalid'),
            (envelope(example() | {'schema_version': 2}), 'unsupported'),
            (envelope(example() | {'llm': {}}), 'invalid'),
            ({'schema_version': 5}, 'unsupported'),
            (envelope(example() | {'schema_version': True}), 'invalid'),
            (envelope(example() | {'schema_version': 1.0}), 'invalid'),
        ]:
            self.assertEqual(audit.parse_report(json.dumps(data))['state'], expected)
        self.assertEqual(audit.parse_report('{broken')['state'], 'invalid')
        path = self.repo / '.git/ez/audits/new'
        path.mkdir(parents=True)
        self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'incomplete')

    def test_snapshot_excludes_stale_and_requires_unique_new(self):
        self.run_file('old')
        before = audit.snapshot(self.repo)
        self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'missing')
        fresh = self.run_file('new')
        raw = fresh.read_bytes()
        imported = audit.collect(before, self.repo, self.dest)
        self.assertEqual(imported['state'], 'valid')
        self.assertEqual(imported['summary']['execution_id'], 'new')
        self.assertEqual((self.dest / 'ez/audits/new/report.json').read_bytes(), raw)
        self.run_file('another')
        self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'ambiguous')

    def test_bounds_duplicate_json_and_historical_ambiguity(self):
        before = audit.snapshot(self.repo)
        path = self.run_file()
        with patch('benchmark.audit.MAX_FILE_BYTES', 10):
            self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'collection_error')
        raw = json.dumps(envelope()).replace('"schema_version": 2', '"schema_version": 2, "schema_version": 2', 1)
        self.assertEqual(audit.parse_report(raw)['state'], 'invalid')
        output = self.root / 'historical'
        for name in ['a', 'b']:
            summary = example() | {'execution_id': name}
            dump(output / 'journals/ez/audits' / name / 'report.json', envelope(summary))
        self.assertEqual(audit.reimport(output)['state'], 'ambiguous')
        dump(output / 'resolution.json', {'audit': {'artifacts': ['ez/audits/a/report.json']}})
        self.assertEqual(audit.reimport(output)['summary']['execution_id'], 'a')

    def test_execution_id_must_match_directory(self):
        before = audit.snapshot(self.repo)
        path = self.run_file('expected')
        dump(path, envelope())
        self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'invalid')

    def test_native_report_and_detailed_evidence(self):
        before = audit.snapshot(self.repo)
        report = self.run_file(summary=example('native-success'))
        imported = audit.collect(before, self.repo, self.dest)
        self.assertEqual(imported['summary']['llm']['model_calls'], 0)
        self.assertFalse((report.parent / 'run.json').exists())
        (report.parent / 'run.json').write_text('{"schema_version": 4}')
        imported = audit.collect(before, self.repo, self.dest)
        self.assertEqual(imported['state'], 'valid')
        self.assertTrue((self.dest / report.parent.relative_to(self.repo / '.git') / 'run.json').is_file())

    def test_failed_execution_collected_and_classified_without_stderr(self):
        before = audit.snapshot(self.repo)
        s = example('provider-failure')
        self.run_file(summary=s)
        imported = audit.collect(before, self.repo, self.dest)
        r = {'exit_code': s['outcome']['exit_code'], 'audit': imported, 'stderr': 'looks successful'}
        self.assertEqual(classify(r, None), 'PROVIDER_ERROR')
        self.assertTrue(imported['artifacts'])
        r['exit_code'] = 0
        self.assertEqual(metrics.failure_origin(r), None)
        self.assertIn('exit codes disagree', audit.consistency(imported, r)[0])
        self.assertEqual(classify(r, {'checks': [{'category': 'functional', 'status': 'PASS'}]}), 'SUCCESS')

    def test_collection_failure_and_symlink_boundaries(self):
        before = audit.snapshot(self.repo)
        path = self.run_file()
        private = self.root / 'private.txt'
        private.write_text('never-collect-this-private-value')
        (path.parent / 'sensitive').symlink_to(private)
        imported = audit.collect(before, self.repo, self.dest)
        self.assertEqual(imported['state'], 'collection_error')
        for p in self.dest.rglob('*'):
            if p.is_file():
                self.assertNotIn('never-collect-this-private-value', p.read_text())
        path.parent.rename(path.parent.with_name('moved'))
        path.parent.symlink_to(path.parent.with_name('moved'), target_is_directory=True)
        self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'discovery_error')

    def test_parent_symlink_hardlink_special_and_snapshot_failures(self):
        import os
        private = self.root / 'private'
        private.mkdir()
        (self.repo / '.git/ez').symlink_to(private, target_is_directory=True)
        self.assertIn('error', audit.snapshot(self.repo))
        self.assertEqual(audit.collect(audit.snapshot(self.repo), self.repo, self.dest)['state'], 'discovery_error')
        (self.repo / '.git/ez').unlink()
        before = audit.snapshot(self.repo)
        path = self.run_file()
        unrelated = self.root / 'secret'
        unrelated.write_text('sensitive')
        os.link(unrelated, path.parent / 'hardlink')
        self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'collection_error')
        (path.parent / 'hardlink').unlink()
        os.mkfifo(path.parent / 'pipe')
        self.assertEqual(audit.collect(before, self.repo, self.dest)['state'], 'collection_error')

    def test_allowlisted_import_and_confidential_retention(self):
        s = example()
        s['secret_custom_field'] = 'private-prompt'
        s['llm']['raw_response'] = 'private-provider-data'
        s['llm']['usage']['unrecognized'] = {'status': 'complete', 'value': 42, 'calls': 2}
        s['outcome']['failure'] = {'category': 'unknown', 'code': 'unknown', 'stage': 'execution', 'retryable': None, 'message': 'private-error'}
        data = envelope(s, raw_api_key='runtime-secret')
        imported = audit.parse_report(json.dumps(data))
        public = json.dumps(imported)
        for secret in ['private-prompt', 'private-provider-data', 'private-error', 'runtime-secret', 'unrecognized']:
            self.assertNotIn(secret, public)
        before = audit.snapshot(self.repo)
        target = self.run_file()
        dump(target, data)
        imported = audit.collect(before, self.repo, self.dest, ['runtime-secret'])
        self.assertNotIn('runtime-secret', (self.dest / 'ez/audits' / target.parent.name / 'report.json').read_text())
        self.assertEqual(imported['state'], 'valid')

    def test_configured_model_consistency_does_not_confuse_action_identity(self):
        s = example()
        s['llm']['models'] = ['auxiliary/model', 'different/action-identity']
        imported = observed(s)
        profile = {'provider': s['model']['provider'], 'model': s['model']['configured_model']}
        self.assertEqual(audit.consistency(imported, {'exit_code': 0}, profile=profile), [])
        self.assertTrue(audit.consistency(imported, {'exit_code': 0}, profile=profile | {'model': 'another-model'}))

    def test_semantic_invalid_counters_and_usage(self):
        for mutate in [lambda s: s['resolution'].update(attempts=-1),
                       lambda s: s['resolution'].update(attempts=10**400),
                       lambda s: s['llm']['usage']['input_tokens'].update(calls=1),
                       lambda s: s['llm']['usage']['input_tokens'].update(status='partial', calls=2),
                       lambda s: s['llm'].update(failed_model_calls=999),
                       lambda s: s['llm']['cost'].update(status='complete', amount=0)]:
            s = example()
            mutate(s)
            self.assertEqual(observed(s)['state'], 'invalid')

    def test_historical_import_append_only(self):
        output = self.root / 'result'
        output.mkdir()
        source = output / 'journals/ez/audits' / example()['execution_id'] / 'report.json'
        dump(source, envelope())
        original = source.read_bytes()
        for _ in range(2):
            self.assertEqual(audit.reimport(output)['state'], 'valid')
        self.assertEqual(len(list((output / 'audit-imports').iterdir())), 2)
        self.assertEqual(source.read_bytes(), original)

    def test_unsupported_reimport_preserves_selected_observation(self):
        output = self.root / 'result'
        source = output / 'journals/ez/audits' / example()['execution_id'] / 'report.json'
        dump(source, envelope() | {'schema_version': 1})
        previous = {'id': 'previous'}
        dump(output / 'latest-audit.json', previous)
        self.assertEqual(audit.reimport(output)['state'], 'unsupported')
        self.assertEqual(read(output / 'latest-audit.json'), previous)

    def test_failed_collection_is_not_functional_failure(self):
        before = audit.snapshot(self.repo)
        self.run_file()
        with patch('benchmark.audit.retain', side_effect=OSError('sensitive failure message')):
            imported = audit.collect(before, self.repo, self.dest)
        self.assertEqual(imported['state'], 'collection_error')
        self.assertNotIn('sensitive failure message', json.dumps(imported))
        e = {'checks': [{'category': 'git', 'status': 'PASS'}, {'category': 'functional', 'status': 'PASS'}]}
        self.assertEqual(classify({'exit_code': 0, 'audit': imported}, e), 'SUCCESS')


class MetricTests(unittest.TestCase):
    def test_known_zero_unavailable_partial_and_field_coverage(self):
        zero = metrics.values(resolution(example('native-success')))
        self.assertEqual(zero['input_tokens']['value'], 0)
        self.assertEqual(zero['input_tokens']['status'], 'complete')
        self.assertEqual(zero['model_invocations_per_attempt']['status'], 'not_applicable')
        missing = metrics.values({'duration': 1, 'exit_code': 0})
        self.assertIsNone(missing['input_tokens']['value'])
        partial = metrics.values(resolution(example('partial-usage')))
        self.assertEqual(partial['input_tokens']['status'], 'partial')
        self.assertIsNotNone(partial['input_tokens']['value'])
        s = example()
        s['llm']['models'] = ['fixture/a', 'fixture/b']
        s['llm']['duration_ms'] = 9999
        r = resolution(s)
        v = metrics.values(r)
        self.assertGreater(v['model_seconds']['value'], r['duration'])
        self.assertEqual(v['input_tokens']['status'], 'complete')
        self.assertEqual(v['reasoning_tokens']['status'], 'unavailable')
        self.assertEqual(v['total_tokens']['value'], s['llm']['usage']['total_tokens']['value'])
        self.assertIsNone(v['cost']['value'])
        self.assertIsNone(v['http_requests']['value'])

    def test_overlapping_resolution_counters_not_summed(self):
        s = example()
        s['resolution'].update(attempts=1, automatic_retries=2, validation_driven_revisions=2, user_requested_revisions=1)
        values = metrics.values(resolution(s))
        self.assertEqual(values['resolution.attempts']['value'], 1)
        self.assertEqual(values['resolution.automatic_retries']['value'], 2)
        self.assertEqual(values['resolution.validation_driven_revisions']['value'], 2)

    def test_recovered_proposal_still_requires_hidden_checks(self):
        s = example()
        s['resolution'].update(attempts=2, automatic_retries=1, validation_driven_revisions=1)
        s['validation'].update(executions=2, failed=1, passed=1)
        result = resolution(s)
        values = metrics.values(result)
        self.assertEqual(values['resolution.attempts']['value'], 2)
        self.assertEqual(values['resolution.automatic_retries']['value'], 1)
        self.assertEqual(values['resolution.validation_driven_revisions']['value'], 1)
        self.assertEqual(values['validation.failed']['value'], 1)
        evaluation = {'checks': [{'category': 'git', 'status': 'PASS'}, {'category': 'functional', 'status': 'PASS'}]}
        self.assertEqual(classify(result, evaluation), 'SUCCESS')
        evaluation['checks'][1]['status'] = 'FAIL'
        self.assertEqual(classify(result, evaluation), 'FUNCTIONAL_FAILURE')

    def test_aggregate_reports_the_observed_contract(self):
        old = {'status': 'SUCCESS', 'resolution': resolution()}
        previous = {'outer_schema_version': 1, 'summary_schema_version': 1}
        old['resolution']['audit'].update(outer_schema_version=1, provenance=previous)
        current = {'status': 'SUCCESS', 'resolution': resolution()}
        self.assertEqual(metrics.aggregate([old], 1)['contract'], previous)
        self.assertEqual(metrics.aggregate([current], 1)['contract'], audit.PROVENANCE)
        self.assertIsNone(metrics.aggregate([current, old], 2)['contract'])

    def test_failure_categories_and_external_precedence(self):
        for category, expected in [('provider', 'PROVIDER_ERROR'), ('git', 'RESOLUTION_FAILED'), ('resolution', 'RESOLUTION_FAILED'),
                                   ('validation', 'RESOLUTION_FAILED'), ('configuration', 'INFRASTRUCTURE_ERROR'),
                                   ('internal', 'INFRASTRUCTURE_ERROR'), ('interruption', 'RESOLUTION_FAILED'), ('unknown', 'RESOLUTION_FAILED')]:
            s = example('provider-failure')
            s['outcome']['failure']['category'] = category
            self.assertEqual(classify(resolution(s, code=s['outcome']['exit_code']), None), expected)
        self.assertEqual(classify({'exit_code': -9, 'timeout': True}, None), 'TIMEOUT')
        good = {'checks': [{'category': 'git', 'status': 'PASS'}, {'category': 'functional', 'status': 'PASS'}]}
        self.assertEqual(classify(resolution(), good), 'SUCCESS')
        good['checks'][1]['status'] = 'FAIL'
        self.assertEqual(classify(resolution(), good), 'FUNCTIONAL_FAILURE')
        good['checks'][0]['status'] = 'FAIL'
        self.assertEqual(classify(resolution(), good), 'RESOLUTION_FAILED')
        s = example('provider-failure')
        s['outcome']['failure']['category'] = 'validation'
        s['validation'].update(executions=1, failed=1)
        self.assertEqual(metrics.failure_origin(resolution(s, code=1)), 'validation')
        self.assertEqual(metrics.failure_origin(resolution(s, code=2)), 'unknown')
        self.assertTrue(audit.consistency(observed(), {'exit_code': 0}, {'unfinished': ['rebase-merge']}, {'type': 'rebase'}))

    def test_aggregate_complete_only_and_failed_resources(self):
        records = [{'status': 'SUCCESS', 'resolution': resolution()},
                   {'status': 'PROVIDER_ERROR', 'resolution': resolution(example('partial-usage'), code=1)},
                   {'status': 'RESOLUTION_FAILED', 'resolution': resolution()},
                   {'status': 'SUCCESS', 'resolution': {'exit_code': 0, 'duration': 1}}]
        a = aggregate(records, 5)['observability']
        m = a['metrics']['input_tokens']
        self.assertEqual(m['coverage'], {'complete': 2, 'partial': 1, 'unavailable': 2, 'not_applicable': 0})
        self.assertEqual(m['complete']['statistics']['n'], 2)
        self.assertEqual(m['failed_complete']['statistics']['n'], 1)
        self.assertEqual(m['partial_subtotals']['statistics']['n'], 1)
        self.assertEqual(a['metrics']['reasoning_tokens']['coverage']['complete'], 0)
        self.assertEqual(a['states']['valid'], 3)
        self.assertEqual(a['states']['missing'], 2)
        self.assertEqual(aggregate(records, 5)['end_to_end_success']['denominator'], 5)

    def test_report_pairing_retains_missing_repetitions_and_coverage(self):
        from benchmark.reporting import compare
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for side in ['left', 'right']:
                matrix = [{'scenario': 'scenario', 'operation': 'merge', 'profile': side, 'repetition': i} for i in [1, 2]]
                entries = []
                for index in [0, 1]:
                    if side == 'right' and index == 0:
                        continue
                    runid = side + str(index)
                    summary = example('partial-usage') if side == 'right' else example()
                    summary['model']['configured_model'] = side
                    metadata = {'id': runid, 'scenario': {'id': 'scenario', 'difficulty': 1}, 'operation': {'id': 'merge', 'type': 'merge'},
                                'profile': {'name': side, 'model': side}, 'executable': {}, 'status': 'RESOLUTION_FAILED',
                                'resolution': resolution(summary, code=0)}
                    dump(root / 'results' / runid / 'metadata.json', metadata)
                    entries.append({'matrix_index': index, 'id': runid})
                dump(root / 'results' / side / 'campaign.json', {'matrix': matrix, 'runs': entries})
            compared = compare(root, root / 'results/left', root / 'results/right')
            pair = compared['matched_pairs'][0]
            self.assertFalse(compared['compatible'])
            self.assertTrue(pair['paired_observability']['coverage_differs'])
            self.assertEqual(pair['paired_observability']['metrics']['llm.model_calls']['complete_pairs'], 1)
            self.assertEqual(pair['paired_observability']['metrics']['input_tokens']['complete_pairs'], 0)
            self.assertEqual(pair['right']['missing'], 1)
            # A planned second profile remains ambiguous even when none of its
            # runs completed; missingness must not select a model cohort.
            campaign = read(root / 'results/left/campaign.json')
            campaign['matrix'].append({'scenario': 'scenario', 'operation': 'merge', 'profile': 'not-executed', 'repetition': 1})
            dump(root / 'results/left/campaign.json', campaign)
            ambiguous = compare(root, root / 'results/left', root / 'results/right')['matched_pairs'][0]['paired_observability']
            self.assertTrue(ambiguous['diagnostics'])
            self.assertEqual(ambiguous['metrics']['llm.model_calls']['complete_pairs'], 0)

    def test_paired_comparison_requires_complete_compatible_semantics(self):
        left = [{'status': 'SUCCESS', 'resolution': resolution()}]
        right = [{'status': 'SUCCESS', 'resolution': resolution(example('partial-usage'))}]
        pair = metrics.paired(left, right, 2)
        self.assertEqual(pair['metrics']['input_tokens']['complete_pairs'], 0)
        self.assertEqual(pair['metrics']['llm.model_calls']['complete_pairs'], 1)
        right[0]['resolution']['audit']['provenance'] = {'summary_schema_version': 2}
        self.assertEqual(metrics.paired(left, right, 2)['semantic_compatible_pairs'], 0)
        self.assertEqual(metrics.paired(left, right, 2)['metrics']['input_tokens']['complete_pairs'], 0)


if __name__ == '__main__':
    unittest.main()
