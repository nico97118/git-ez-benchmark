"""Deterministic group persistence, provenance and migration regression tests."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from benchmark.common import dump, fingerprint, read
from benchmark.scenarios import discover
from benchmark.preparation import preflight
from benchmark.storage import (allocate_campaign, register, locate, limits,
                               digest, configuration, linked_run)
from benchmark.reporting import report

ROOT = Path(__file__).resolve().parent.parent


class StorageFixture:
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name).resolve()
        shutil.copytree(ROOT / 'schemas', self.root / 'schemas')
        for sid in ('001-clean-integration', '002-textual-modification'):
            shutil.copytree(ROOT / 'scenarios' / sid, self.root / 'scenarios' / sid)
        self.binary = self.root / 'fixture'
        self.binary.write_text('#!/bin/sh\nexit 0\n'); self.binary.chmod(0o755)
        self.profiles = {name: {'name': name, 'provider': 'openai', 'model': model,
                               'endpoint': 'https://openrouter.ai/api/v1/chat/completions',
                               'executable': str(self.binary), 'settings': {'agentMaxTurns': 12, 'agentMaxToolCalls': 40, 'temperature': temperature}}
                         for name, model, temperature in [('a', 'vendor/model-a', 0), ('b', 'vendor/model-b', 0), ('b-hot', 'vendor/model-b', 0.8)]}

    def tearDown(self):
        self.temporary.cleanup()

    def context(self, profiles=None, timeout=None):
        image = {'id': 'sha256:' + '1'*64, 'architecture': 'arm64', 'os': 'linux', 'image': 'fixture', 'digests': []}
        def response(docker, command, *args, **kwargs):
            return {'exit_code': 0, 'timeout': False, 'stdout': 'git version fixture\n' if command[0] == 'git' else 'git-ez fixture\n', 'stderr': ''}
        with patch('benchmark.execution.Docker.inspect', return_value=image), patch('benchmark.execution.Docker.run', new=response):
            return preflight(self.root, profiles or self.profiles, timeout)

    def campaign(self, context=None, partial=False, missing=(), campaign_id='campaign-fixture'):
        context = context or self.context()
        cases = context['corpus']['cases']
        matrix = [{'scenario': c['scenario'], 'difficulty': c['difficulty'], 'operation': c['operation']['id'],
                   'operation_type': c['operation']['type'], 'profile': name, 'repetition': 1}
                  for c in (cases[:1] if partial else cases) for name in self.profiles]
        path, campaign = allocate_campaign(context, {'name': 'fixture'}, self.profiles, matrix, campaign_id)
        for index, row in enumerate(matrix):
            runid = 'run-' + campaign_id + '-' + str(index)
            campaign['runs'].append({'matrix_index': index, 'id': runid, 'path': 'runs/' + runid})
            if index in missing:
                continue
            c = next(c for c in cases if (c['scenario'], c['operation']['id']) == (row['scenario'], row['operation']))
            scenario = next(d for _, d in discover(self.root) if d['id'] == row['scenario'])
            runpath = path / 'runs' / runid
            binary = next(iter(context['binaries'].values()))
            resolution = {'exit_code': 0, 'timeout': False, 'duration': 2.0, 'timeout_seconds': c['limits']['resolution_timeout'], 'metrics': {}}
            metadata = {'schema_version': 1, 'id': runid, 'created': '2026-01-01T00:00:00Z', 'scenario': scenario,
                        'operation': c['operation'], 'profile': self.profiles[row['profile']], 'campaign': path.name,
                        'scenario_fingerprint': c['scenario_fingerprint'], 'evaluation_fingerprint': c['evaluation_fingerprint'],
                        'evaluation_revision': context['corpus']['evaluation_revision'], 'initial': c['initial'],
                        'environment': c['resolution_image'] | {'limits': c['limits']['resources'], 'network': 'bridge'},
                        'executable': binary, 'status': 'SUCCESS', 'isolated': True, 'resolution': resolution,
                        'reference': c | {'executable': {k: binary[k] for k in ('version','sha256')}, 'evaluation_revision': context['corpus']['evaluation_revision'],
                                          'evaluation_contract': context['corpus']['evaluation_contract']}}
            evaluation = {'schema_version': 1, 'status': 'SUCCESS', 'checks': [{'id': 'git-index', 'category': 'git', 'status': 'PASS'},
                          {'id': 'behavior', 'description': 'Expected behavior', 'category': 'functional', 'status': 'PASS'}],
                          'scenario_fingerprint': c['scenario_fingerprint'], 'evaluation_fingerprint': c['evaluation_fingerprint'],
                          'evaluator_fingerprint': context['corpus']['evaluation_revision'], 'contract_fingerprint': context['corpus']['evaluation_contract'],
                          'environment': c['evaluation_image']}
            dump(runpath / 'metadata.json', metadata); dump(runpath / 'resolution.json', resolution)
            dump(runpath / 'evaluations/evaluation-1/evaluation.json', evaluation)
            dump(runpath / 'latest-evaluation.json', {'id': 'evaluation-1'})
            (runpath / 'repository').mkdir()
            (runpath / 'repository/evidence.txt').write_text('preserved bytes\n')
        dump(path / 'campaign.json', campaign)
        return path



class StorageTests(StorageFixture, unittest.TestCase):
    def test_identity_and_default_rendering_are_independent(self):
        a = self.context()
        dump(a['group'] / 'report.json', {'presentation': 'changed'})
        b = self.context()
        self.assertEqual(a['group'], b['group'])
        altered = self.context(timeout=600)
        self.assertNotEqual(a['group'].parent, altered['group'].parent)
        binary = next(iter(a['binaries'].values())) | {'sha256': 'f'*64}
        self.assertNotEqual(a['group'], register(self.root, a['corpus'], binary))
        self.binary.write_text('#!/bin/sh\nexit 1\n')
        self.assertNotEqual(a['group'], self.context()['group'])

    def test_execution_semantics_change_creates_a_new_reference(self):
        original = self.context()
        with patch('benchmark.contracts.EXECUTION_VERSION', 999):
            revised = self.context()
        self.assertNotEqual(original['group'].parent, revised['group'].parent)
        with patch('benchmark.contracts.EVALUATION_VERSION', 999):
            evaluated = self.context()
        self.assertNotEqual(original['group'].parent, evaluated['group'].parent)

    def test_host_git_version_is_provenance_not_corpus_identity(self):
        from benchmark.workspace import state
        original = self.context()
        def another_host(repo):
            return state(repo) | {'git_version': 'git version another-host'}
        with patch('benchmark.workspace.state', side_effect=another_host):
            revised = self.context()
        self.assertEqual(original['group'], revised['group'])
        self.assertNotIn('git_version', original['corpus']['cases'][0]['initial'])

    def test_limits_checked_before_version_probe(self):
        bad = copy.deepcopy(self.profiles); bad['b']['settings']['agentMaxTurns'] = 99
        with patch('benchmark.execution.Docker.inspect') as inspect:
            with self.assertRaisesRegex(ValueError, 'share resolution limits'):
                self.context(bad)
        self.assertFalse(inspect.called)

    def test_proposal_check_budget_is_shared_across_models(self):
        profiles = copy.deepcopy(self.profiles)
        for profile in profiles.values():
            profile['check'] = ['make', 'test']
            profile['settings']['validationAttempts'] = 2
        a, b = profiles['a'], profiles['b']
        self.assertEqual(limits({}, a)['agent']['validationAttempts'], 2)
        self.assertNotIn('validationAttempts', configuration(a)['settings'])
        b['settings'].pop('validationAttempts')
        b['settings']['validationattempts'] = 4
        with patch('benchmark.execution.Docker.inspect') as inspect:
            with self.assertRaisesRegex(ValueError, 'share resolution limits'):
                self.context(profiles)
        inspect.assert_not_called()

    def test_ambiguous_budget_cannot_depend_on_serialized_key_order(self):
        profile = self.profiles['a']
        profile['check'] = ['make', 'test']
        profile['settings'].update(validationattempts=4, validationAttempts=2)
        with self.assertRaisesRegex(ValueError, 'Duplicate case-insensitive'):
            limits({}, profile)

    def test_configuration_identity_ignores_alias_and_credentials(self):
        profile = self.profiles['a']
        changed = profile | {'name': 'alias', 'credential_env': 'PRIVATE_ENV', 'executable': '/different/path'}
        self.assertEqual(configuration(profile), configuration(changed))
        self.assertNotEqual(configuration(profile), configuration(self.profiles['b']))
        self.assertNotEqual(configuration(self.profiles['b']), configuration(self.profiles['b-hot']))

    def test_nested_lookup_and_missing_matrix_slots(self):
        path = self.campaign(missing=(0,))
        self.assertEqual(locate(self.root, path.name), path)
        campaign = read(path / 'campaign.json')
        runid = campaign['runs'][1]['id']
        self.assertEqual(locate(self.root, runid), path / 'runs' / runid)
        summary = report(self.root, path)['summary']
        self.assertEqual(summary['planned'], 12)
        self.assertEqual(summary['missing'], 1)
        self.assertEqual(summary['end_to_end_success']['numerator'], 11)
        self.assertTrue(campaign['comparative'])
        self.assertFalse(read(self.campaign(partial=True, campaign_id='campaign-partial') / 'campaign.json')['comparative'])

    def test_old_evaluation_is_not_replaced_by_modified_tests(self):
        path = self.campaign()
        run = linked_run(self.root, path, read(path / 'campaign.json')['runs'][0])
        changed = read(run / 'evaluations/evaluation-1/evaluation.json')
        changed['evaluation_fingerprint'] = 'different-tests'
        changed['checks'][-1]['status'] = 'FAIL'; changed['status'] = 'FUNCTIONAL_FAILURE'
        dump(run / 'evaluations/evaluation-2/evaluation.json', changed)
        dump(run / 'latest-evaluation.json', {'id': 'evaluation-2'})
        self.assertEqual(report(self.root, run)['summary']['outcomes']['SUCCESS'], 1)

    def test_lookup_and_links_refuse_symlinks_and_escapes(self):
        path = self.campaign()
        (self.root / 'results/link').symlink_to(path, target_is_directory=True)
        for value in ['../outside', self.root, self.root / 'results', 'link']:
            with self.assertRaises(ValueError):
                locate(self.root, value)
        with self.assertRaises(ValueError):
            linked_run(self.root, path, {'id': 'run-escape', 'path': '../../outside'})

    def test_manifest_tampering_is_not_silently_overwritten(self):
        ctx = self.context()
        dump(ctx['group'] / 'group.json', {'executable': 'tampered'})
        with self.assertRaises(ValueError):
            register(self.root, ctx['corpus'], next(iter(ctx['binaries'].values())))

    def test_migration_preserves_bytes_and_is_idempotent(self):
        from benchmark.migration import migrate
        context = self.context()
        path = self.campaign(context)
        campaign = read(path / 'campaign.json')
        legacy = self.root / 'results/campaign-legacy'
        campaign['id'] = legacy.name
        for link in campaign['runs']:
            source = path / link.pop('path')
            metadata = read(source / 'metadata.json')
            metadata.pop('reference'); metadata.pop('evaluation_revision')
            metadata['campaign'] = legacy.name
            dump(source / 'metadata.json', metadata)
            shutil.move(source, self.root / 'results' / link['id'])
        for key in ('corpus_id', 'group_id', 'comparative', 'executable', 'configurations'):
            campaign.pop(key)
        dump(legacy / 'campaign.json', campaign)
        orphan = self.root / 'results/run-orphan'
        shutil.copytree(self.root / 'results' / campaign['runs'][0]['id'], orphan)
        m = read(orphan / 'metadata.json'); m['id'] = orphan.name; m['campaign'] = None
        dump(orphan / 'metadata.json', m)
        dump(self.root / 'results/run-not-owned/metadata.json', {'id':'run-not-owned'})
        dump(self.root / 'results/qualification-proof/qualification.json', {'status':'PASS'})
        shutil.rmtree(context['group'].parent)
        inventory = [{'data': d, 'scenario_fingerprint': fingerprint(p), 'evaluation_fingerprint': fingerprint(p / 'evaluation')} for p, d in discover(self.root)]
        with patch('benchmark.migration.history', return_value=[inventory]):
            preview = migrate(self.root)
            self.assertEqual(preview['actions'][0]['action'], 'migrate')
            self.assertTrue(legacy.exists())
            self.assertTrue(any(a['action']=='migrate-partial' for a in preview['actions']))
            migrated = migrate(self.root, apply=True)
            self.assertTrue(legacy.exists())
            destination = self.root / 'results' / migrated['actions'][0]['destination']
            runid = campaign['runs'][0]['id']
            self.assertEqual((destination / 'runs' / runid / 'repository/evidence.txt').read_text(), 'preserved bytes\n')
            migrate(self.root, apply=True, prune=True)
            self.assertFalse(legacy.exists())
            self.assertEqual(migrate(self.root, apply=True, prune=True)['actions'], [])
            self.assertEqual(locate(self.root, runid), destination / 'runs' / runid)
            self.assertTrue((self.root / 'results/run-not-owned/metadata.json').exists())
            self.assertTrue((self.root / 'results/qualification-proof/qualification.json').exists())
            orphan_path = locate(self.root, 'run-orphan')
            self.assertFalse(read(orphan_path.parent.parent / 'campaign.json')['comparative'])


class IndividualPreparationTests(StorageFixture, unittest.TestCase):
    def test_single_run_preflight_does_not_inspect_or_prepare_unrelated_cases(self):
        from benchmark.scenarios import scenario
        from benchmark.workspace import prepare
        from benchmark.preparation import preflight
        directory, data = scenario(self.root, '001')
        # An unrelated scenario cannot block lookup or preparation of this case.
        (self.root / 'scenarios/002-textual-modification/scenario.yaml').write_text('invalid: true')
        self.assertEqual(scenario(self.root, '001')[1]['id'], data['id'])
        image = {'id': 'sha256:' + '1'*64, 'architecture': 'arm64', 'os': 'linux'}
        response = {'exit_code': 0, 'timeout': False, 'stdout': 'fixture', 'stderr': ''}
        with patch('benchmark.execution.Docker.inspect', return_value=image), \
             patch('benchmark.execution.Docker.run', return_value=response), \
             patch('benchmark.workspace.prepare', wraps=prepare) as prepared:
            context = preflight(self.root, self.profiles, selected=(directory, data, data['operations'][0]))
        self.assertEqual(prepared.call_count, 1)
        self.assertEqual(context['corpus']['scope'], 'individual')
        self.assertEqual(len(context['corpus']['cases']), 1)
        path, campaign = allocate_campaign(context, {'name': 'debug'}, self.profiles, [])
        self.assertFalse(campaign['comparative'])
