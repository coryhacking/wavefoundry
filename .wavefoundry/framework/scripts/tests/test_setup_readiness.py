"""Read-only bootstrap assessment and real isolated SQLite observations."""
from __future__ import annotations

import contextlib
import json
from collections import namedtuple
import ast
import inspect
import io
from contextlib import redirect_stderr, redirect_stdout
import os
from pathlib import Path
import sqlite3
import shutil
import shlex
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import setup_readiness as readiness

FRESH_INSTALL_LOG = '# Install log\n\nInitial MCP vocabulary: spec-tools-v1\n'


class SetupReadinessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.index = self.root / '.wavefoundry/index'
        self.index.mkdir(parents=True)
        target = self.root / '.wavefoundry/framework/scripts'
        target.mkdir(parents=True)
        for name in readiness.SOURCE_FILES:
            (target / name).parent.mkdir(parents=True, exist_ok=True)  # wf_server/ entries
            shutil.copy2(SCRIPTS / name, target / name)
        (self.root / 'docs').mkdir()
        (self.root / 'docs/workflow-config.json').write_text('{}')
        # A fresh install: the renamed spec tools need no migration (wave 24buu).
        (self.root / '.wavefoundry/install-log.md').write_text(FRESH_INSTALL_LOG)
        self.venv = self.root / 'venv'
        python = self.venv / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        python.parent.mkdir(parents=True)
        python.touch()
        (self.venv / 'pyvenv.cfg').write_text(f'version = {sys.version_info.major}.{sys.version_info.minor}.0')
        self.env = patch.dict(os.environ, {'WAVEFOUNDRY_TOOL_VENV': str(self.venv)})
        self.env.start(); self.addCleanup(self.env.stop)
        readiness._site().mkdir(parents=True)
        self.deps = patch.object(readiness, '_dependencies', return_value=[])
        self.deps.start(); self.addCleanup(self.deps.stop)
        self.database = self.index / 'index.sqlite'
        self.conn = sqlite3.connect(self.database)
        self.addCleanup(self.conn.close)
        self.conn.executescript('CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT); CREATE TABLE build_layer_meta(key TEXT PRIMARY KEY,value TEXT); CREATE TABLE build_state(id INTEGER PRIMARY KEY,status TEXT,generation INTEGER); INSERT INTO build_state VALUES(1,"complete",1);')
        self.versions = readiness._versions()
        for key, value in self.versions.items():
            if key == 'store_schema_version' or key.startswith('graph:'):
                self.conn.execute('INSERT INTO meta VALUES(?,?)', (key, value))
        self.conn.execute('INSERT INTO meta VALUES(?,?)', ('lexical_statistics', json.dumps({'version': int(self.versions['lexical_statistics.version'])})))
        for key, value in {'walker_version': self.versions['walker_version'],
                           'chunker_versions': json.dumps({name: self.versions['chunker_version'] for name in ('docs', 'code')}),
                           'model_versions': json.dumps({name: self.versions[name + '_model'] for name in ('docs', 'code')})}.items():
            self.conn.execute('INSERT INTO build_layer_meta VALUES(?,?)', (key, value))
        self.conn.commit()

    def assess(self, **kwargs):
        return readiness.assess_setup(self.root, **kwargs)

    def test_setup_remedy_uses_checkout_launcher_and_round_trips_arguments(self):
        with patch.object(readiness, '_dependencies', return_value=['missing>=1']):
            result = self.assess()
        action = next(action for action in result['actions'] if action['kind'] == 'setup')
        self.assertEqual(action['argv'], [str(self.root / '.wavefoundry/bin/wf') if os.name != 'nt'
                                        else str(self.root / '.wavefoundry/bin/wf.cmd'),
                                        'setup', '--root', str(self.root)])
        self.assertIn(readiness.format_command(action['argv']), readiness.format_text(result))
        self.assertFalse((self.root / '.wavefoundry/bin').exists())

    def test_repository_launcher_quotes_posix_and_windows_special_paths(self):
        root = str(self.root / "repo space O'Brien & literal$()")
        argv = readiness.repository_launcher_argv(root, 'setup', '--root', root, windows=False)
        self.assertEqual(argv[0], root + '/.wavefoundry/bin/wf')
        self.assertEqual(shlex.split(readiness.format_command(argv, windows=False)), argv)
        windows_root = "C:\\Repo space\\O'Brien & literal$()"
        argv = readiness.repository_launcher_argv(windows_root, 'setup', '--root', windows_root, windows=True)
        self.assertEqual(argv, [windows_root + '\\.wavefoundry\\bin\\wf.cmd', 'setup', '--root', windows_root])
        self.assertEqual(readiness.format_command(argv, windows=True), '& ' + ' '.join(
            "'" + value.replace("'", "''") + "'" for value in argv))

    def test_deprecated_runtime_is_additive_and_retains_independent_failures(self):
        Version = namedtuple('Version', 'major minor micro')
        for minor in (11, 12, 13, 14):
            with self.subTest(minor=minor), patch.object(sys, 'version_info', Version(3, minor, 9)):
                (self.venv / 'pyvenv.cfg').write_text(f'version = 3.{minor}.9')
                readiness._site().mkdir(parents=True, exist_ok=True)
                for failure in ('none', 'dependency', 'ownership', 'runtime'):
                    with self.subTest(failure=failure):
                        (self.venv / 'pyvenv.cfg').write_text(f'version = 3.{minor if failure != "runtime" else 99}.9')
                        owner = patch.object(readiness, '_owner', side_effect=ValueError('owner invalid')) if failure == 'ownership' else patch.object(readiness, '_owner', return_value=(False, []))
                        with owner, patch.object(readiness, '_dependencies', return_value=['missing'] if failure == 'dependency' else []), \
                             redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                            observed = self.assess()
                            with patch.object(readiness.runtime_advisory, 'python_runtime_advisory', return_value=None):
                                baseline = self.assess()
                        for field in ('status', 'reasons', 'actions', 'startup_blocked'):
                            self.assertEqual(observed[field], baseline[field], (field, observed))
                        self.assertEqual(readiness.exit_code(observed), readiness.exit_code(baseline))
                        self.assertEqual(readiness.format_text(observed), readiness.format_text(baseline))
                        self.assertEqual(len(observed['advisories']), int(minor < 14))
                        if minor < 14:
                            self.assertEqual(observed['advisories'][0]['actual_version'], f'3.{minor}.9')
                        self.assertEqual(out.getvalue(), '')
                        self.assertEqual(err.getvalue(), '')
                        if failure == 'none':
                            self.assertEqual(observed['status'], 'ready')
                            self.assertFalse(observed['startup_blocked'])
                            self.assertEqual(observed['actions'], [])
                        else:
                            self.assertNotEqual(observed['status'], 'ready')

    def test_below_minimum_remains_blocked_without_deprecation_advisory(self):
        Version = namedtuple('Version', 'major minor micro')
        with patch.object(sys, 'version_info', Version(3, 10, 9)):
            (self.venv / 'pyvenv.cfg').write_text('version = 3.10.9')
            readiness._site().mkdir(parents=True, exist_ok=True)
            result = self.assess()
        self.assertTrue(result['startup_blocked'])
        self.assertEqual(result['status'], 'action_required')
        self.assertEqual(result['advisories'], [])
        self.assertIn('environment_incompatible', [item['code'] for item in result['reasons']])

    def test_ready_without_stamp_and_no_application_writes(self):
        before = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        result = self.assess()
        self.assertEqual(result['status'], 'ready', result)
        self.assertEqual(readiness.exit_code(result), 0)
        after = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(before, after)
        self.assertNotIn('sqlite3', readiness.__dict__)

    def test_missing_dependency_checked_despite_matching_stamp(self):
        readiness.write_setup_stamp(self.root)
        with patch.object(readiness, '_dependencies', return_value=['apsw==3.53.4.0']):
            result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertTrue(result['startup_blocked'])
        self.assertEqual(result['actions'][0]['kind'], 'setup')

    def test_old_schema_recommends_setup(self):
        self.conn.execute("UPDATE meta SET value='7' WHERE key='store_schema_version'"); self.conn.commit()
        self.assertEqual(self.assess()['status'], 'action_required')

    def test_newer_schema_suppresses_setup_even_if_dependencies_missing(self):
        self.conn.execute("UPDATE meta SET value='999' WHERE key='store_schema_version'"); self.conn.commit()
        with patch.object(readiness, '_dependencies', return_value=['numpy']):
            result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(result['actions'], [])

    def test_lexical_producer_newer_is_not_ready(self):
        self.conn.execute("UPDATE meta SET value=? WHERE key='lexical_statistics'", (json.dumps({'version': 999}),)); self.conn.commit()
        self.assertEqual(self.assess()['status'], 'indeterminate')

    def test_stale_loaded_assessor_returns_restart_without_sql_or_setup(self):
        identity = readiness.capture_loaded_identity(); identity['sources']['setup_readiness.py'] = 'old'
        with patch.object(readiness, '_storage_probe', side_effect=AssertionError('SQL should not run')):
            result = self.assess(loaded_identity=identity)
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(result['actions'], [{'kind': 'restart', 'argv': []}])

    def test_timeout_is_indeterminate(self):
        with patch.object(readiness, '_storage_probe', side_effect=subprocess.TimeoutExpired('probe', .01)):
            result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertIn('probe_timeout', [r['code'] for r in result['reasons']])

    def test_probe_timeout_guidance_retains_a_persistent_cause(self):
        error = subprocess.TimeoutExpired('probe', .01)
        with patch.object(readiness, '_storage_probe', side_effect=error):
            pure = self.assess()
            readiness.write_setup_stamp(self.root)
            (self.root / 'docs/workflow-config.json').write_text('{"indexing":{"include_tests":true}}')
            mixed = self.assess()
        self.assertIn('Run the check again', readiness.format_text(pure))
        self.assertIn('requires no setup', readiness.format_text(pure))
        self.assertFalse(pure['actions'])
        self.assertFalse(readiness.is_transient(mixed))
        self.assertEqual({r['code'] for r in mixed['reasons']}, {'setup_inputs_changed', 'probe_timeout'})
        self.assertNotIn('requires no setup', readiness.format_text(mixed))
        # An unproven database suppresses mutation advice until a settled check.
        self.assertFalse(mixed['actions'])
        self.assertEqual(self.assess()['actions'][0]['kind'], 'setup')

    def test_real_child_deadline_and_isolation_flags(self):
        with patch.object(readiness, '_SQL_PROBE', 'import time; time.sleep(10)'):
            result = self.assess(timeout_seconds=.05)
        self.assertEqual(result['status'], 'indeterminate')
        with patch.object(readiness.subprocess, 'run', wraps=subprocess.run) as run:
            self.assess()
        self.assertEqual(run.call_args.args[0][1:4], ['-I', '-S', '-B'])

    def test_wal_snapshot_sees_newer_schema_before_checkpoint(self):
        self.conn.execute('PRAGMA journal_mode=WAL')
        self.conn.execute("UPDATE meta SET value='999' WHERE key='store_schema_version'"); self.conn.commit()
        result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertTrue(any('newer' in item['message'] for item in result['reasons']))

    def test_malformed_ownership_suppresses_setup(self):
        (self.root / '.wavefoundry/upgrade-in-progress.json').write_text('{}')
        with patch.object(readiness, '_dependencies', return_value=['numpy']):
            result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertFalse(any(a['kind'] == 'setup' for a in result['actions']))

    def test_configuration_change_after_stamp_requests_setup(self):
        readiness.write_setup_stamp(self.root)
        (self.root / 'docs/workflow-config.json').write_text('{"indexing":{"include_tests":true}}')
        result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)

    def test_setup_notes_edit_after_stamp_does_not_request_setup(self):
        config = self.root / 'docs/workflow-config.json'
        config.write_text('{"setup":{"notes":"a","dep_install_timeout_seconds":100}}')
        readiness.write_setup_stamp(self.root)
        config.write_text('{"setup":{"notes":"b","dep_install_timeout_seconds":100}}')
        self.assertEqual(self.assess()['status'], 'ready')
        config.write_text('{"setup":{"notes":"b","dep_install_timeout_seconds":200}}')
        result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertIn('setup_inputs_changed', [reason['code'] for reason in result['reasons']])
        # A string-valued setting and a non-dict section still count.
        for before, after in (('{"indexing":{"notes":"a","model":"x"}}', '{"indexing":{"notes":"a","model":"y"}}'),
                              ('{"platforms":["claude"]}', '{"platforms":["codex"]}')):
            with self.subTest(after=after):
                config.write_text(before)
                readiness.write_setup_stamp(self.root)
                self.assertEqual(self.assess()['status'], 'ready')
                config.write_text(after)
                self.assertEqual(self.assess()['status'], 'action_required')

    def test_changed_metadata_signature(self):
        path = readiness._site() / 'numpy-1.0.dist-info'
        path.mkdir(); meta = path / 'METADATA'; meta.write_text('Name: numpy\nVersion: 1.0\n')
        before = readiness.assessment_signature(self.root)
        meta.write_text('Name: numpy\nVersion: 2.0\n')
        self.assertNotEqual(before, readiness.assessment_signature(self.root))

    def test_metadata_extras_without_import_or_pth_execution(self):
        self.deps.stop()
        marker = self.root / 'executed'
        (readiness._site() / 'probe.pth').write_text(f'import pathlib; pathlib.Path({str(marker)!r}).touch()')
        for name, version, extra in [('httpx', '0.28.0', 'Provides-Extra: socks\nRequires-Dist: socksio==1.*; extra == "socks"\n'), ('socksio', '1.0.0', '')]:
            path = readiness._site() / f'{name}-{version}.dist-info'; path.mkdir()
            (path / 'METADATA').write_text(f'Name: {name}\nVersion: {version}\n' + extra)
        with patch.object(readiness, 'REQUIRED_IMPORTS', {'httpx[socks]': 'socksio'}), patch.object(readiness, 'GPU_ACCEL_IMPORTS', {}):
            self.assertEqual(readiness._dependencies(), [])
        self.assertFalse(marker.exists())

    def test_mcp_2_is_reported_missing_and_mcp_1_is_not(self):
        # Wave 1z822: mcp 2.x removed mcp.server.fastmcp, so the declared pin must flag it.
        self.deps.stop()
        spec = next(key for key, module in readiness.REQUIRED_IMPORTS.items() if module == 'mcp')
        info = readiness._site() / 'mcp.dist-info'
        info.mkdir()
        for version, expected in (('2.2.0', [spec]), ('1.28.1', [])):
            with self.subTest(version=version):
                (info / 'METADATA').write_text(f'Name: mcp\nVersion: {version}\nProvides-Extra: cli\n')
                with patch.object(readiness, 'REQUIRED_IMPORTS', {spec: 'mcp'}), patch.object(readiness, 'GPU_ACCEL_IMPORTS', {}):
                    self.assertEqual(readiness._dependencies(), expected)

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'POSIX FIFO fixture')
    def test_fifo_rejected_before_open(self):
        path = self.root / 'fifo'; os.mkfifo(path)
        with patch.object(Path, 'open', side_effect=AssertionError('must reject before open')):
            with self.assertRaises(readiness.ObservationError):
                readiness._read(path)

    def test_provider_canonical_environment_changes_signature(self):
        before = readiness.assessment_signature(self.root)
        with patch.dict(os.environ, {readiness.REQUESTED_PROVIDER_ENV: 'nvidia'}):
            self.assertNotEqual(before, readiness.assessment_signature(self.root))

    def test_other_host_preferences_do_not_change_stamp_projection(self):
        path = self.root / '.codex/config.toml'; path.parent.mkdir()
        entry = '[mcp_servers.wavefoundry]\ncommand="python3"\nargs=' + json.dumps([str(self.root / '.wavefoundry/framework/scripts/server.py'), '--root', str(self.root)])
        path.write_text('model="one"\n' + entry)
        readiness.write_setup_stamp(self.root)
        path.write_text('model="two"\n' + entry)
        self.assertEqual(self.assess()['status'], 'ready')
        path.write_text(entry.replace('python3', 'wrong-python'))
        self.assertEqual(self.assess()['status'], 'action_required')

    def test_different_target_framework_never_ready(self):
        path = self.root / '.wavefoundry/framework/scripts/setup_readiness.py'
        path.write_text(path.read_text() + '\n# changed target\n')
        result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(result['actions'], [])

    def test_valid_recorded_archive_continuation_preserved(self):
        identity = {'device': self.root.stat().st_dev, 'inode': self.root.stat().st_ino}
        migration_id = 'a' * 32
        pack = str(self.root / 'original.zip')
        argv = [sys.executable, str(self.root / '.wavefoundry/framework/scripts/upgrade_wavefoundry.py'), '--root', str(self.root), '--pack', pack, '--yes', '--confirm-hosts-stopped']
        action = {'root': str(self.root), 'root_identity': identity, 'migration_id': migration_id, 'checkpoint_started_at': 'then', 'command_argv': argv}
        receipt = {'receipt_version': 2, 'kind': 'index_sqlite_schema8', 'state': 'restart_required', 'index_dir': str(self.index), 'root_identity': identity, 'migration_id': migration_id, 'pack_path': pack, 'restart_action': action}
        checkpoint = {'started_at': 'then', 'storage_migration_id': migration_id, 'zip_path': pack, 'action_required': action}
        (self.index / 'sqlite-migration.json').write_text(json.dumps(receipt))
        (self.root / '.wavefoundry/upgrade-in-progress.json').write_text(json.dumps(checkpoint))
        with patch.object(readiness, '_dependencies', return_value=['numpy']):
            result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertEqual(result['actions'], [{'kind': 'resume', 'argv': argv}])
        self.assertTrue(result['startup_blocked'])
        original_interpreter = action['command_argv'][0]
        action['command_argv'][0] = '/tmp/untrusted/python3'
        checkpoint['action_required'] = action
        (self.root / '.wavefoundry/upgrade-in-progress.json').write_text(json.dumps(checkpoint))
        rejected = self.assess()
        self.assertEqual(rejected['status'], 'indeterminate')
        self.assertEqual(rejected['actions'], [])
        action['command_argv'][0] = original_interpreter
        checkpoint['root_identity'] = {'device': -1, 'inode': -1}
        (self.root / '.wavefoundry/upgrade-in-progress.json').write_text(json.dumps(checkpoint))
        self.assertEqual(self.assess()['status'], 'indeterminate')
        del checkpoint['root_identity']
        action['command_argv'] += ['--force']
        checkpoint['action_required'] = action
        (self.root / '.wavefoundry/upgrade-in-progress.json').write_text(json.dumps(checkpoint))
        result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(result['actions'], [])

    def test_storage_identity_diagnostics_preserve_record_bytes_on_accept_and_refusal(self):
        identity = {'device': self.root.stat().st_dev + 17, 'inode': self.root.stat().st_ino}
        receipt = {'receipt_version': 2, 'kind': 'index_sqlite_schema8', 'state': 'complete',
                   'index_dir': str(self.index), 'root_identity': identity, 'migration_id': 'b' * 32}
        path = self.index / 'sqlite-migration.json'
        for changed_inode in (False, True):
            if changed_inode:
                identity['inode'] += 1
            path.write_text(json.dumps(receipt))
            before = path.read_bytes()
            result = self.assess()
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(result['storage_identity']['receipt'],
                             {'matches': not changed_inode, 'basis': 'path+inode', 'device_drift': True})
            recovery_errors = [r for r in result['reasons'] if r['code'] == 'recovery_unproven']
            self.assertEqual(bool(recovery_errors), changed_inode)

    def test_venv_executable_removal_invalidates_signature(self):
        before = readiness.assessment_signature(self.root)
        (self.venv / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')).unlink()
        self.assertNotEqual(before, readiness.assessment_signature(self.root))
        self.assertTrue(self.assess()['startup_blocked'])

    def test_unsupported_historical_schema_preserved(self):
        self.conn.execute("UPDATE meta SET value='1' WHERE key='store_schema_version'"); self.conn.commit()
        result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(result['actions'], [])

    def test_newer_legacy_named_database_does_not_recommend_setup(self):
        self.conn.execute("UPDATE meta SET value='999' WHERE key='store_schema_version'"); self.conn.commit()
        self.conn.close()
        self.database.rename(self.index / 'index-state.sqlite')
        result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(result['actions'], [])

    # Wave 1yzcz (1yzcy): stamp projection, provenance and writers.

    def _stamp(self):
        return json.loads((self.index / 'setup-state.json').read_text())

    def test_stamp_ignores_setup_handoff_and_launch_variables(self):
        # Setup sets SETUP_SELECTED_ENV in its own process before writing the stamp;
        # a fresh checker never has it, nor the writer's PYTHONPATH/VIRTUAL_ENV.
        with patch.dict(os.environ, {readiness.SETUP_SELECTED_ENV: 'CoreMLExecutionProvider',
                                     'PYTHONPATH': '/elsewhere', 'VIRTUAL_ENV': '/some/venv'}):
            readiness.write_setup_stamp(self.root)
        self.assertEqual(self._stamp()['environment']['variables'][readiness.SETUP_SELECTED_ENV],
                         'CoreMLExecutionProvider')
        result = self.assess()
        self.assertEqual(result['status'], 'ready', result)

    def test_projection_equal_across_launch_details(self):
        base = readiness._environment_identity()
        varied = json.loads(json.dumps(base))
        varied['python'] = ['/other/python3', f'{sys.version_info.major}.{sys.version_info.minor}.99 (other build)',
                            '/other/prefix', 'd']
        for key in (readiness.SETUP_SELECTED_ENV, 'PYTHONPATH', 'VIRTUAL_ENV'):
            varied['variables'][key] = 'different'
        self.assertEqual(readiness.projected_environment(base), readiness.projected_environment(varied))

    def test_projection_detects_operator_controlled_changes(self):
        base = readiness._environment_identity()
        # Values differ from whatever the running environment pins (the suite runner sets cpu/1).
        provider = 'coreml' if base['variables'].get(readiness.REQUESTED_PROVIDER_ENV) == 'cpu' else 'cpu'
        reranker = '0' if base['variables'].get('WAVEFOUNDRY_DISABLE_RERANKER') == '1' else '1'
        cases = {
            'tool_venv': lambda e: e.__setitem__('tool_venv', '/another/venv'),
            'python_minor': lambda e: e['python'].__setitem__(1, '2.7.18 (legacy)'),
            'provider': lambda e: e['variables'].__setitem__(readiness.REQUESTED_PROVIDER_ENV, provider),
            'reranker': lambda e: e['variables'].__setitem__('WAVEFOUNDRY_DISABLE_RERANKER', reranker),
        }
        for label, mutate in cases.items():
            with self.subTest(label):
                varied = json.loads(json.dumps(base))
                mutate(varied)
                self.assertNotEqual(readiness.projected_environment(base), readiness.projected_environment(varied))

    def test_operator_provider_change_after_stamp_requests_setup(self):
        readiness.write_setup_stamp(self.root)
        changed = 'coreml' if os.environ.get(readiness.REQUESTED_PROVIDER_ENV) == 'cpu' else 'cpu'
        with patch.object(readiness, '_dependencies', return_value=[]), \
                patch.dict(os.environ, {readiness.REQUESTED_PROVIDER_ENV: changed}):
            result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertIn('setup_inputs_changed', [r['code'] for r in result['reasons']])

    def test_changed_stamp_fields_are_specific_and_omit_untrusted_values(self):
        readiness.write_setup_stamp(self.root)
        original = self._stamp()
        stamp_path = self.index / 'setup-state.json'
        for label, change in (
            ('tool environment path', lambda s: s['environment'].update(tool_venv='private-path')),
            ('Python major/minor', lambda s: s['environment']['python'].__setitem__(1, '2.7.private')),
            (readiness.REQUESTED_PROVIDER_ENV, lambda s: s['environment']['variables'].update(
                {readiness.REQUESTED_PROVIDER_ENV: 'private-setting'})),
            ('docs/workflow-config.json', lambda s: s['configuration'].update({'docs/workflow-config.json': 'private-config'})),
            ('environment (field unavailable)', lambda s: s.pop('environment')),
            ('configuration (field unavailable)', lambda s: s['configuration'].update({'private-key': 'private-value'})),
        ):
            with self.subTest(field=label):
                stamp = json.loads(json.dumps(original))
                stamp.pop('provenance', None)  # Existing supported stamps predate provenance.
                change(stamp)
                stamp_path.write_text(json.dumps(stamp))
                result = self.assess()
                reason = next(r for r in result['reasons'] if r['code'] == 'setup_inputs_changed')
                self.assertEqual(reason['changed_fields'], [label])
                self.assertIn(label, reason['message'])
                self.assertNotIn('private', json.dumps(reason))
                self.assertEqual(result['actions'][0]['kind'], 'setup')

    def test_pre_projection_stamp_compares_by_the_same_rule(self):
        readiness.write_setup_stamp(self.root)
        stamp = self._stamp()
        stamp.pop('provenance')
        stamp['environment']['python'] = ['/old/python3', f'{sys.version_info.major}.{sys.version_info.minor}.1 (old)',
                                          '/old/prefix', '']
        stamp['environment']['variables'][readiness.SETUP_SELECTED_ENV] = 'CPUExecutionProvider'
        (self.index / 'setup-state.json').write_text(json.dumps(stamp))
        self.assertEqual(self.assess()['status'], 'ready')
        stamp['environment']['python'][1] = '3.9.18 (old)'
        (self.index / 'setup-state.json').write_text(json.dumps(stamp))
        self.assertIn('setup_inputs_changed', [r['code'] for r in self.assess()['reasons']])

    def test_use_stamp_false_skips_only_the_stamp_comparison(self):
        readiness.write_setup_stamp(self.root)
        (self.root / 'docs/workflow-config.json').write_text('{"indexing":{"include_tests":true}}')
        self.assertIn('setup_inputs_changed', [r['code'] for r in self.assess()['reasons']])
        result = self.assess(use_stamp=False)
        self.assertEqual(result['status'], 'ready', result)
        with patch.object(readiness, '_dependencies', return_value=['numpy']):
            self.assertIn('dependencies_missing', [r['code'] for r in self.assess(use_stamp=False)['reasons']])

    # Wave 212yk: a stamp difference confined to framework source hashes, at an
    # unchanged VERSION, configuration and environment, requests no setup.

    def _stamp_with_changed_source(self):
        stamp = self._stamp()
        stamp['sources']['setup_index.py'] = '0' * 64
        (self.index / 'setup-state.json').write_text(json.dumps(stamp))

    def test_source_only_stamp_difference_is_a_limitation_not_a_setup_request(self):
        (self.root / '.wavefoundry/framework/VERSION').write_text('1.0.0+aaaa\n')
        readiness.write_setup_stamp(self.root)
        self.assertNotIn(readiness.SOURCE_ONLY_STAMP_LIMITATION, self.assess()['limitations'])
        self._stamp_with_changed_source()
        result = self.assess()
        self.assertEqual(result['status'], 'ready', result)
        self.assertEqual(result['reasons'], [])
        self.assertEqual(result['actions'], [])
        self.assertIn('Framework sources differ from the setup stamp at the same framework version; '
                      'live checks decided readiness.', result['limitations'])
        self.assertNotIn(readiness.SOURCE_ONLY_STAMP_LIMITATION, self.assess(use_stamp=False)['limitations'])

    def test_application_edits_do_not_request_setup_or_rewrite_stamp(self):
        readiness.write_setup_stamp(self.root)
        stamp_path = self.index / 'setup-state.json'
        before = stamp_path.read_bytes()
        source = self.root / 'application.py'
        source.write_text('print("changed application")\n')
        result = self.assess()
        self.assertEqual(result['status'], 'ready', result)
        self.assertEqual(result['actions'], [])
        self.assertNotIn('setup_inputs_changed', [reason['code'] for reason in result['reasons']])
        self.assertEqual(stamp_path.read_bytes(), before)
        self.assertEqual(source.read_text(), 'print("changed application")\n')

    def _change_version_after_stamp(self):
        version = self.root / '.wavefoundry/framework/VERSION'
        version.write_text('1.0.0+aaaa\n')
        readiness.write_setup_stamp(self.root)
        version.write_text('1.0.1+bbbb\n')
        return version

    def test_version_only_change_leaves_ready_stamp_untouched(self):
        self._change_version_after_stamp()
        stamp = self.index / 'setup-state.json'
        before = stamp.read_bytes()
        result = self.assess()
        self.assertEqual(result['status'], 'ready', result)
        self.assertEqual(result['reasons'], [])
        self.assertEqual(result['actions'], [])
        self.assertIn('Only framework VERSION differs from the setup stamp. Live checks decided readiness.',
                      result['limitations'])
        self.assertEqual(stamp.read_bytes(), before)

    def test_removed_version_still_requests_setup(self):
        version = self._change_version_after_stamp()
        version.unlink()
        result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertEqual(result['actions'][0]['kind'], 'setup')
        self.assertEqual(result['reasons'][0]['changed_fields'], ['.wavefoundry/framework/VERSION'])

    def test_version_exception_requires_a_comparable_stamp(self):
        self._change_version_after_stamp()
        original = self._stamp()
        for fields in ({'.wavefoundry/framework/VERSION': None},
                       {'.wavefoundry/framework/VERSION': 'invalid'}, {'private-key': 'extra'}):
            with self.subTest(fields=fields):
                stamp = {**original, 'configuration': {**original['configuration'], **fields}}
                (self.index / 'setup-state.json').write_text(json.dumps(stamp))
                result = self.assess()
                self.assertEqual(result['status'], 'action_required', result)
                self.assertEqual(result['reasons'][0]['code'], 'setup_inputs_changed')
                self.assertNotIn('private-key', json.dumps(result['reasons']))

    def test_version_change_cannot_hide_a_missing_runtime(self):
        self._change_version_after_stamp()
        self.venv.rename(self.root / 'missing-venv')
        result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertEqual([r['code'] for r in result['reasons']], ['environment_missing'])
        self.assertEqual(result['actions'][0]['kind'], 'setup')

    def test_version_change_preserves_live_dependency_and_database_results(self):
        self._change_version_after_stamp()
        with patch.object(readiness, '_dependencies', return_value=['numpy']):
            result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertEqual([r['code'] for r in result['reasons']], ['dependencies_missing'])
        self.assertTrue(result['startup_blocked'])
        self.assertEqual(result['actions'][0]['kind'], 'setup')

        self.conn.execute("UPDATE meta SET value='999' WHERE key='store_schema_version'")
        self.conn.commit()
        result = self.assess()
        self.assertEqual(result['status'], 'indeterminate', result)
        self.assertIn('newer', result['reasons'][0]['message'])
        self.assertEqual(result['actions'], [])

    def test_version_and_source_change_still_request_setup(self):
        self._change_version_after_stamp()
        self._stamp_with_changed_source()
        result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertEqual(result['reasons'][0]['code'], 'setup_inputs_changed')
        self.assertEqual(result['actions'][0]['kind'], 'setup')

    def test_config_or_environment_drift_requires_setup_even_with_source_or_version_change(self):
        version = self.root / '.wavefoundry/framework/VERSION'
        changed = 'coreml' if os.environ.get(readiness.REQUESTED_PROVIDER_ENV) == 'cpu' else 'cpu'
        cases = {
            'workflow config': lambda: (self.root / 'docs/workflow-config.json').write_text(
                '{"indexing":{"include_tests":true}}'),
            'environment': lambda: os.environ.__setitem__(readiness.REQUESTED_PROVIDER_ENV, changed),
        }
        for label, mutate in cases.items():
            for extra in ('source', 'version', None):
                with self.subTest(change=label, extra=extra), patch.dict(os.environ):
                    version.write_text('1.0.0+aaaa\n')
                    (self.root / 'docs/workflow-config.json').write_text('{}')
                    readiness.write_setup_stamp(self.root)
                    if extra == 'source':
                        self._stamp_with_changed_source()
                    elif extra == 'version':
                        version.write_text('1.0.1+bbbb\n')
                    mutate()
                    result = self.assess()
                    self.assertEqual(result['status'], 'action_required', result)
                    self.assertIn('setup_inputs_changed', [r['code'] for r in result['reasons']])
                    self.assertNotIn(readiness.SOURCE_ONLY_STAMP_LIMITATION, result['limitations'])

    def test_stamp_records_provenance_and_rejects_unknown(self):
        readiness.write_setup_stamp(self.root)
        self.assertEqual(self._stamp()['provenance'], 'setup')
        readiness.write_setup_stamp(self.root, provenance='upgrade')
        self.assertEqual(self._stamp()['provenance'], 'upgrade')
        with self.assertRaises(ValueError):
            readiness.write_setup_stamp(self.root, provenance='other')

    def test_identity_guard_refuses_a_source_change_since_assessment(self):
        identity = readiness.capture_loaded_identity()
        stale = {'sources': dict(identity['sources'], **{'server.py': '0' * 64})}
        with self.assertRaises(readiness.ObservationError):
            readiness.write_setup_stamp(self.root, provenance='adopted', identity=stale)
        self.assertFalse((self.index / 'setup-state.json').exists())
        readiness.write_setup_stamp(self.root, provenance='adopted', identity=identity)
        self.assertEqual(self._stamp()['provenance'], 'adopted')

    def test_exclusive_write_never_replaces_an_existing_stamp(self):
        readiness.write_setup_stamp(self.root)
        before = (self.index / 'setup-state.json').read_bytes()
        with self.assertRaises(FileExistsError):
            readiness.write_setup_stamp(self.root, provenance='adopted', exclusive=True)
        self.assertEqual((self.index / 'setup-state.json').read_bytes(), before)
        self.assertEqual([p.name for p in self.index.iterdir() if p.name.startswith('.setup-state-')], [])

    def test_exclusive_write_falls_back_when_hard_links_are_unsupported(self):
        # Wave 1z2m8: exFAT, many SMB/NAS shares and VM shared folders refuse os.link.
        import errno as _errno
        with patch.object(readiness.os, 'link', side_effect=OSError(_errno.EPERM, 'not permitted')):
            readiness.write_setup_stamp(self.root, provenance='adopted', exclusive=True)
            self.assertEqual(self._stamp()['provenance'], 'adopted')
            before = (self.index / 'setup-state.json').read_bytes()
            with self.assertRaises(FileExistsError):
                readiness.write_setup_stamp(self.root, provenance='adopted', exclusive=True)
        self.assertEqual((self.index / 'setup-state.json').read_bytes(), before)
        self.assertEqual([p.name for p in self.index.iterdir() if p.name.startswith('.setup-state-')], [])

    def test_adoption_writes_only_a_missing_or_unreadable_baseline(self):
        identity = readiness.capture_loaded_identity()
        self.assertFalse(readiness.adopt_setup_stamp(self.root, {'status': 'action_required'}, identity))
        self.assertFalse((self.index / 'setup-state.json').exists())
        self.assertTrue(readiness.adopt_setup_stamp(self.root, {'status': 'ready'}, identity))
        self.assertEqual(self._stamp()['provenance'], 'adopted')
        readiness.write_setup_stamp(self.root)
        (self.root / 'docs/workflow-config.json').write_text('{"indexing":{"include_tests":true}}')
        before = (self.index / 'setup-state.json').read_bytes()
        self.assertFalse(readiness.adopt_setup_stamp(self.root, {'status': 'ready'}, identity))
        self.assertEqual((self.index / 'setup-state.json').read_bytes(), before)
        (self.index / 'setup-state.json').write_text('{broken')
        self.assertTrue(readiness.adopt_setup_stamp(self.root, {'status': 'ready'}, identity))
        self.assertEqual(self._stamp()['provenance'], 'adopted')
        other = dict(self._stamp(), schema_version=readiness.SCHEMA_VERSION + 1, provenance='setup')
        (self.index / 'setup-state.json').write_text(json.dumps(other))
        self.assertTrue(readiness.adopt_setup_stamp(self.root, {'status': 'ready'}, identity))
        self.assertEqual(self._stamp()['schema_version'], readiness.SCHEMA_VERSION)
        self.assertEqual(self._stamp()['provenance'], 'adopted')

    def test_unreadable_advisory_stamp_does_not_force_setup(self):
        (self.index / 'setup-state.json').write_text('{broken')
        result = self.assess()
        self.assertEqual(result['status'], 'ready', result)
        self.assertTrue(any('stamp is unreadable' in value for value in result['limitations']))

    def test_tampered_ready_stamp_cannot_override_newer_database(self):
        readiness.write_setup_stamp(self.root)
        path = self.index / 'setup-state.json'
        stamp = json.loads(path.read_text()); stamp.update(status='ready', storage_schema_version='8')
        path.write_text(json.dumps(stamp))
        self.conn.execute("UPDATE meta SET value='999' WHERE key='store_schema_version'"); self.conn.commit()
        before = path.read_bytes()
        result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(path.read_bytes(), before)

    def test_ownership_changed_during_snapshot_never_ready(self):
        original = readiness._storage_probe
        def changing_probe(*args):
            observed = original(*args)
            (self.root / '.wavefoundry/upgrade-in-progress.json').write_text('{}')
            return observed
        with patch.object(readiness, '_storage_probe', side_effect=changing_probe):
            result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        reason = next(r for r in result['reasons'] if r['code'] == 'inputs_changed')
        self.assertIn('.wavefoundry/upgrade-in-progress.json', reason['changed_fields'])
        self.assertIn('Run the check again', reason['message'])
        self.assertEqual(result['actions'], [])

    def test_malformed_database_preserved(self):
        self.conn.close(); self.database.write_bytes(b'not a SQLite database')
        before = self.database.read_bytes()
        result = self.assess()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(result['actions'], [])
        self.assertEqual(self.database.read_bytes(), before)

    def test_busy_database_returns_indeterminate_without_setup(self):
        self.conn.execute('BEGIN EXCLUSIVE')
        try:
            result = self.assess(timeout_seconds=.5)
        finally:
            self.conn.rollback()
        self.assertEqual(result['status'], 'indeterminate')
        self.assertEqual(result['actions'], [])

    def test_wal_commit_invalidates_monitor_signature(self):
        self.conn.execute('PRAGMA journal_mode=WAL')
        self.conn.execute("UPDATE meta SET value='7' WHERE key='store_schema_version'"); self.conn.commit()
        before = readiness.assessment_signature(self.root)
        self.conn.execute("UPDATE meta SET value='999' WHERE key='store_schema_version'"); self.conn.commit()
        self.assertNotEqual(before, readiness.assessment_signature(self.root))

    def test_assessment_has_no_product_walk_and_at_most_one_child(self):
        (self.root / 'product').mkdir()
        (self.root / 'product/source.py').write_text('never inspected')
        with patch.object(readiness.os, 'walk', side_effect=AssertionError('product walk')), patch.object(Path, 'rglob', side_effect=AssertionError('recursive walk')), patch.object(readiness.subprocess, 'run', wraps=subprocess.run) as run:
            self.assertEqual(self.assess()['status'], 'ready')
        self.assertEqual(run.call_count, 1)

    def test_command_format_posix_and_windows_are_shell_correct(self):
        argv = ['python3', "C:\\repo space\\O'Brien\\setup.py", '--root', 'root with space']
        result = {'status': 'action_required', 'reasons': [], 'actions': [{'kind': 'resume', 'argv': argv}]}
        formatter = readiness.format_command
        with patch.object(readiness, 'format_command', side_effect=lambda args: formatter(args, windows=False)):
            self.assertIs(readiness.os, os)
            posix = readiness.format_text(result).splitlines()[1]
        self.assertEqual(shlex.split(posix), argv)
        with patch.object(readiness, 'format_command', side_effect=lambda args: formatter(args, windows=True)):
            self.assertIs(readiness.os, os)
            windows = readiness.format_text(result).splitlines()[1]
        self.assertEqual(windows, '& ' + ' '.join("'" + value.replace("'", "''") + "'" for value in argv))
        self.assertIn("O''Brien", windows)

    def test_real_setup_continuation_requires_checkpoint_root_identity(self):
        from sqlite_storage_migration import restart_command
        identity = {'device': self.root.stat().st_dev, 'inode': self.root.stat().st_ino}
        migration_id = 'b' * 32
        saved_args = ['--root', str(self.root), '--include-tests']
        generated = restart_command(self.root, None, entry_path='setup', setup_args=saved_args)
        action = {'root': str(self.root), 'root_identity': identity, 'migration_id': migration_id,
                  'checkpoint_started_at': 'then', 'entry_path': 'setup', **generated}
        receipt = {'receipt_version': 2, 'kind': 'index_sqlite_schema8', 'state': 'restart_required',
                   'index_dir': str(self.index), 'root_identity': identity, 'migration_id': migration_id,
                   'entry_path': 'setup', 'setup_args': saved_args, 'installed_framework_sha256': 'f' * 64,
                   'restart_action': action}
        checkpoint = {'started_at': 'then', 'storage_migration_id': migration_id,
                      'entry_path': 'setup', 'root_identity': identity, 'action_required': action}
        (self.index / 'sqlite-migration.json').write_text(json.dumps(receipt))
        checkpoint_path = self.root / '.wavefoundry/upgrade-in-progress.json'
        checkpoint_path.write_text(json.dumps(checkpoint))
        result = self.assess()
        self.assertEqual(result['status'], 'action_required', result)
        self.assertEqual(result['actions'], [{'kind': 'resume', 'argv': generated['command_argv']}])
        del checkpoint['root_identity']; checkpoint_path.write_text(json.dumps(checkpoint))
        refused = self.assess()
        self.assertEqual(refused['status'], 'indeterminate')
        self.assertEqual(refused['actions'], [])

    def test_failed_setup_pairs_ordinary_resume_with_legacy_recovery(self):
        import sqlite_storage_migration as migration

        identity = {'device': self.root.stat().st_dev, 'inode': self.root.stat().st_ino}
        owner = {'entry_path': 'setup', 'root_identity': identity,
                 'installed_framework_sha256': 'b' * 64}
        mid = 'a' * 32
        checkpoint = dict(owner, storage_migration_id=mid, failed_phase='setup_storage',
                          started_at='then', setup_args=['--unexpected-option'])
        lock_path = self.root / '.wavefoundry/upgrade-in-progress.json'
        receipt = dict(owner, receipt_version=2, kind='index_sqlite_schema8',
                       migration_id=mid, state='quiesced', index_dir=str(self.index))
        archive = self.index / 'sqlite-migration.json'
        launcher = readiness.repository_launcher_argv(self.root, 'setup', '--root', str(self.root))
        for pending in (False, True):
            if pending:
                archive.write_text(json.dumps(receipt))
            lock_path.write_text(json.dumps(dict(checkpoint, setup_failure='ordinary failure')))
            result = self.assess()
            self.assertEqual(result['status'], 'action_required', result)
            self.assertEqual(readiness.exit_code(result), 1)
            self.assertEqual(result['actions'], [{'kind': 'resume', 'argv': launcher}])
            reason = next(r for r in result['reasons'] if r['code'] == 'recovery_pending')
            self.assertIn('setup_storage', reason['message'])
            self.assertIn('ordinary failure', reason['message'])
        for stored in ('storage_legacy_source_unreadable: docs. ' + migration.LEGACY_RECOVERY_GUIDANCE,
                       'MigrationRequired: storage_legacy_source_unreadable: docs',
                       'MigrationRequired: storage_vector_invalid: source vector'):
            with self.subTest(stored=stored):
                lock_path.write_text(json.dumps(dict(checkpoint, setup_failure=stored)))
                result = self.assess()
                self.assertEqual(result['status'], 'action_required')
                self.assertEqual(result['actions'], [])
                self.assertIn('recover a duplicate', result['reasons'][0]['message'])
                self.assertIn('Remain paused', result['reasons'][0]['message'][:220])
                self.assertIn('receipts', result['reasons'][0]['message'])
        continuation = [sys.executable, str(self.root / '.wavefoundry/framework/scripts/setup_wavefoundry.py'),
                        '--root', str(self.root), '--confirm-hosts-stopped']
        action = dict(owner, root=str(self.root), migration_id=mid, checkpoint_started_at='then',
                      command_argv=continuation)
        lock_path.write_text(json.dumps(dict(checkpoint, setup_args=[], setup_failure=stored, action_required=action)))
        held = self.assess()
        self.assertEqual(held['actions'], [])
        self.assertIn('recover a duplicate', held['reasons'][0]['message'])
        for overrides in ({'root_identity': {}}, {'storage_migration_id': 'c' * 32},
                          {'zip_path': 'unexpected.zip'}, {'action_required': {}},
                          {'failed_phase': 'bad phase'}, {'failed_phase': None}):
            lock_path.write_text(json.dumps(dict(checkpoint, **overrides)))
            result = self.assess()
            self.assertEqual(result['status'], 'indeterminate', overrides)
            self.assertEqual(result['actions'], [], overrides)
            self.assertIn('recovery_unproven', [r['code'] for r in result['reasons']])
        archive.unlink()
        del checkpoint['installed_framework_sha256']
        lock_path.write_text(json.dumps(checkpoint))
        self.assertEqual(self.assess()['actions'], [])

    def test_real_renderers_reach_ready_fixed_point_for_all_hosts_twice(self):
        import render_platform_surfaces as renderer
        producers = (
            ('.mcp.json', renderer.render_mcp_json),
            ('.cursor/mcp.json', renderer.render_cursor_mcp_json),
            ('.junie/mcp/mcp.json', renderer.render_junie_mcp_json),
            ('.agents/mcp_config.json', renderer.render_antigravity_mcp_json),
            ('.codex/config.toml', renderer.render_codex_mcp_config),
        )
        for iteration in range(2):
            for relative, produce in producers:
                with self.subTest(iteration=iteration, host=relative):
                    produce(self.root)
                    entry = readiness._surface_entry(self.root, relative)
                    self.assertTrue(readiness._valid_surface_entry(self.root, entry, relative), entry)
                    result = self.assess()
                    self.assertEqual(result['status'], 'ready', result)
            readiness.write_setup_stamp(self.root)

    def test_surface_cwd_root_and_unknown_variables_are_checked(self):
        relative = '.cursor/mcp.json'
        path = self.root / relative; path.parent.mkdir()
        def write(entry):
            path.write_text(json.dumps({'mcpServers': {'wavefoundry': entry}}))
        entry = {'command': 'python3', 'args': ['.wavefoundry/framework/scripts/server.py'], 'cwd': '${workspaceFolder}'}
        write(entry)
        self.assertEqual(self.assess()['status'], 'ready')
        before_signature = readiness.assessment_signature(self.root)
        before_identity = readiness._configuration_identity(self.root)
        entry['cwd'] = str(self.root / 'elsewhere'); write(entry)
        self.assertNotEqual(before_signature, readiness.assessment_signature(self.root))
        self.assertNotEqual(before_identity, readiness._configuration_identity(self.root))
        self.assertEqual(self.assess()['status'], 'action_required')
        entry['cwd'] = str(self.root); entry['args'] += ['--root', str(self.root / 'elsewhere')]; write(entry)
        self.assertEqual(self.assess()['status'], 'action_required')
        entry['args'][-1] = str(self.root); write(entry)
        self.assertEqual(self.assess()['status'], 'ready')
        entry['cwd'] = '${unknownWorkspace}'; write(entry)
        self.assertEqual(self.assess()['status'], 'indeterminate')

    def test_junie_argument_base_is_config_directory(self):
        entry = {'command': 'python3', 'args': ['../../.wavefoundry/framework/scripts/server.py']}
        self.assertTrue(readiness._valid_surface_entry(self.root, entry, '.junie/mcp/mcp.json'))
        self.assertFalse(readiness._valid_surface_entry(self.root, entry, '.mcp.json'))
        entry['args'] = ['.wavefoundry/framework/scripts/server.py']
        self.assertFalse(readiness._valid_surface_entry(self.root, entry, '.junie/mcp/mcp.json'))

    def test_all_canonical_setup_parser_options_survive_real_continuation(self):
        from sqlite_storage_migration import restart_command
        identity = {'device': self.root.stat().st_dev, 'inode': self.root.stat().st_ino}
        migration_id = 'c' * 32

        def assess_saved(saved):
            action = {'root': str(self.root), 'root_identity': identity, 'migration_id': migration_id,
                      'checkpoint_started_at': 'then', 'entry_path': 'setup',
                      **restart_command(self.root, None, entry_path='setup', setup_args=saved)}
            receipt = {'receipt_version': 2, 'kind': 'index_sqlite_schema8', 'state': 'restart_required',
                       'index_dir': str(self.index), 'root_identity': identity, 'migration_id': migration_id,
                       'entry_path': 'setup', 'setup_args': saved, 'installed_framework_sha256': 'f' * 64,
                       'restart_action': action}
            checkpoint = {'started_at': 'then', 'storage_migration_id': migration_id,
                          'entry_path': 'setup', 'root_identity': identity, 'action_required': action}
            (self.index / 'sqlite-migration.json').write_text(json.dumps(receipt))
            (self.root / '.wavefoundry/upgrade-in-progress.json').write_text(json.dumps(checkpoint))
            return self.assess(), action['command_argv']

        # Derive the census from the shared producer grammar rather than mirror
        # a second option allowlist in either the assessor or its regression.
        values = {'--root': str(self.root), '--model-bundle': str(self.root / 'offline models.zip'),
                  '--model-bundle-model-set-version': '7'}
        options = []
        import setup_requirements
        for node in ast.walk(ast.parse(inspect.getsource(setup_requirements.parse_args))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'add_argument':
                flags = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
                boolean = any(key.arg == 'action' and isinstance(key.value, ast.Constant) and key.value.value == 'store_true' for key in node.keywords)
                for flag in flags:
                    options.append([flag] if boolean else [flag, values[flags[0]]])
        self.assertGreater(len(options), 15)
        for option in options:
            with self.subTest(option=option):
                result, command = assess_saved(['--root', str(self.root), *option])
                self.assertEqual(result['status'], 'action_required', result)
                self.assertEqual(result['actions'], [{'kind': 'resume', 'argv': command}])
        for invalid in (['--unsupported'], ['--force'], ['--no-optimize'], ['--model-bundle'], ['--help']):
            with self.subTest(invalid=invalid):
                stdout, stderr = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    result, _ = assess_saved(invalid)
                self.assertEqual(result['status'], 'indeterminate', result)
                self.assertEqual(result['actions'], [])
                self.assertEqual(stdout.getvalue(), '')
                self.assertEqual(stderr.getvalue(), '')


class SpecToolReadinessTests(unittest.TestCase):
    """Wave 24buu (24ax3) AC-11: a pulled legacy install is pointed at wf setup."""

    assess = SetupReadinessTests.assess

    def setUp(self):
        SetupReadinessTests.setUp(self)
        outside = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, {
            'CLAUDE_CONFIG_DIR': str(outside / 'claude'), 'CODEX_HOME': str(outside / 'codex'),
            'WAVEFOUNDRY_MANAGED_SETTINGS_PATH': str(outside / 'managed-settings.json')}))
        (self.root / '.wavefoundry/install-log.md').unlink()  # an installation from before the rename
        (self.root / '.claude').mkdir()
        (self.root / '.claude/settings.local.json').write_text(json.dumps(
            {'permissions': {'allow': ['mcp__wavefoundry__wf_get_change']}}), encoding='utf-8')

    def spec_reason(self, result):
        return [reason for reason in result['reasons'] if reason['code'] == 'spec_tools_withheld']

    def test_withheld_spec_tools_recommend_setup_until_setup_ran(self):
        with patch.object(readiness, '_valid_surface_entry', return_value=True):
            result = self.assess()
            [reason] = self.spec_reason(result)
            self.assertEqual(reason['tools'], ['wf_add_spec', 'wf_close_spec', 'wf_get_spec',
                                               'wf_new_spec', 'wf_remove_spec'])
            self.assertEqual(result['status'], 'action_required')
            self.assertIn('setup', [action['kind'] for action in result['actions']])
            import render_platform_surfaces
            with contextlib.redirect_stdout(io.StringIO()):
                render_platform_surfaces.migrate_spec_tool_permissions(self.root)  # what wf setup runs
            self.assertEqual(self.spec_reason(self.assess()), [])

    def test_aliased_spec_name_reports_the_verification_it_needs(self):
        from declaration_support import base_declaration
        overrides = {"distribution_tools": ("wf_close_change",)}
        for aliases, expected in (({"wf_close_spec": "wf_close_change"}, True), ({}, False)):
            with self.subTest(aliases=aliases), base_declaration(
                    EXTENSION_MODULES=("distribution_tools",), EXTENSION_OVERRIDES=overrides,
                    EXTENSION_TOOL_ALIASES=aliases):
                [reason] = self.spec_reason(self.assess())
                self.assertEqual("wf_close_spec" in reason["tools"], expected)

    def test_a_route_setup_cannot_change_is_not_reported(self):
        (self.root / '.claude/settings.local.json').write_text(json.dumps(
            {'permissions': {'deny': ['mcp__wavefoundry__wf_*_change']}}), encoding='utf-8')
        self.assertEqual(self.spec_reason(self.assess()), [])

    def test_policy_inputs_are_in_the_assessment_signature(self):
        before = readiness.assessment_signature(self.root)
        (self.root / '.wavefoundry/install-log.md').write_text(FRESH_INSTALL_LOG)
        self.assertNotEqual(readiness.assessment_signature(self.root), before)


if __name__ == '__main__':
    unittest.main()
