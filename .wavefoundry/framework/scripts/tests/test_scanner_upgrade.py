"""Incoming scanner checks run before publishing framework or local rule bytes."""
from __future__ import annotations
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import textwrap
import unittest
from unittest.mock import patch
import zipfile

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import scanner_upgrade as preflight
import upgrade_wavefoundry as upgrade


class IncomingScannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.pack = Path(cls.scratch.name)/'incoming.zip'
        source = SCRIPTS.parents[2]
        with zipfile.ZipFile(cls.pack, 'w', zipfile.ZIP_DEFLATED) as archive:
            for path in (source/preflight.FRAMEWORK).rglob('*'):
                rel = path.relative_to(source).as_posix()
                if path.is_file() and preflight._selected(rel):
                    if rel.endswith('/scan-rules.toml'):
                        archive.writestr(rel, 'wavefoundryProfile="betterleaks-v2-8f376ff9"\n[[rules]]\nid="framework-fixture"\nregex="SYNTHETIC"\n')
                    else:
                        archive.write(path, rel)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.local=self.root/preflight.PROJECT_RULES
        self.local.parent.mkdir(parents=True)
        self.installed=self.root/preflight.FRAMEWORK/'scan-rules.toml'
        self.installed.parent.mkdir(parents=True)
        self.installed.write_text('[[rules]]\nid="old"\nregex="SYNTHETIC"\n')

    def inspect(self, text):
        self.local.write_text(text)
        before=self.local.read_bytes(),self.installed.read_bytes()
        result=preflight.inspect_project_rules(self.root,self.pack)
        self.assertEqual(before,(self.local.read_bytes(),self.installed.read_bytes()))
        return result

    def test_trusted_staged_fixture_observes_isolated_process(self):
        # The operator-selected pack supplies executable scanner code. These
        # checks observe only a fixed locale control, synthetic keys and flags.
        fixture = self.root / 'trusted-fixture.zip'
        scripts = preflight.FRAMEWORK + '/scripts/wave_lint_lib/'
        with zipfile.ZipFile(fixture, 'w') as archive:
            archive.writestr(scripts + '__init__.py', '')
            archive.writestr(scripts + 'betterleaks_worker.py', 'class WorkerError(Exception): pass\n')
            archive.writestr(scripts + 'secrets_validators.py', textwrap.dedent("""\
                import os
                import sys

                def _load_toml(path):
                    assert sys.flags.isolated and sys.flags.dont_write_bytecode
                    assert sys.dont_write_bytecode
                    assert os.environ.get('LC_ALL') == 'C'
                    assert 'WF_PREVIEW_TEST_SENTINEL' not in os.environ
                    assert 'PYTHONPATH' not in os.environ
                    return {}

                def load_merged_ruleset(root):
                    return [], {}, []

                def inspect_ruleset_compatibility(rules):
                    return {'status': 'within_checked_subset'}
                """))
        self.local.write_text('')
        with patch.dict(os.environ, {'LC_ALL': 'C', 'WF_PREVIEW_TEST_SENTINEL': 'fixture',
                                     'PYTHONPATH': str(self.root)}):
            result = preflight.inspect_project_rules(self.root, fixture)
        self.assertEqual(result['status'], 'compatible', result)

    def test_real_worker_validates_without_resolving_a_home(self):
        # A staged test-only guard reproduces the missing Windows profile on any host.
        # Both the validator and its worker still launch with the ordinary environment filter.
        guard = textwrap.dedent("""
            import os
            from pathlib import Path
            _expand = Path.expanduser
            def _without_home(path):
                if str(path).startswith('~'):
                    raise RuntimeError('no home available')
                return _expand(path)
            Path.expanduser = _without_home
            assert not any(key in os.environ for key in (
                'USERPROFILE', 'HOMEDRIVE', 'HOMEPATH', 'WAVEFOUNDRY_TOOL_VENV',
                'PYTHONPATH', 'WF_PREVIEW_TEST_SENTINEL'))
            """)
        guarded = self.root / 'home-free.zip'
        with zipfile.ZipFile(self.pack) as source, zipfile.ZipFile(guarded, 'w') as archive:
            for name in source.namelist():
                data = source.read(name)
                if name.endswith('/wave_lint_lib/__init__.py'):
                    data += guard.encode()
                archive.writestr(name, data)
        parents = ({'USERPROFILE': r'C:\Users\sample'},
                   {'HOMEDRIVE': 'Z:', 'HOMEPATH': r'\users\sample'}, {})
        base = {key: value for key, value in os.environ.items()
                if key not in {'USERPROFILE', 'HOMEDRIVE', 'HOMEPATH', 'HOME'}}
        base.update(PYTHONPATH=str(self.root), WAVEFOUNDRY_TOOL_VENV=str(self.root / 'unused'),
                    WF_PREVIEW_TEST_SENTINEL='private')
        for home in parents:
            with self.subTest(home=tuple(home)), patch.dict(os.environ, {**base, **home}, clear=True):
                self.local.write_text('[allowlist]\npaths=["^safe/"]\n')
                result = preflight.inspect_project_rules(self.root, guarded)
                self.assertEqual(result['status'], 'compatible', result)

    def test_representative_pack_with_conflicting_parent_import_path(self):
        (self.root / 'json.py').write_text('# harmless module with no JSON API\n')
        with patch.dict(os.environ, {'PYTHONPATH': str(self.root)}):
            self.assertEqual(self.inspect('[allowlist]\npaths=["^safe/"]\n')['status'], 'compatible')
            self.assertEqual(self.inspect('filter="true"\n')['status'], 'unsupported')

    def test_windows_environment_preserves_only_system_root_and_locale(self):
        parent = {'SystemRoot': r'C:\Windows', 'LC_ALL': 'C', 'WF_PREVIEW_TEST_SENTINEL': 'fixture'}
        with patch.object(preflight.os, 'name', 'nt'), patch.dict(os.environ, parent, clear=True):
            self.assertEqual(preflight._preview_environment(), {'SystemRoot': parent['SystemRoot'], 'LC_ALL': 'C'})

    def test_real_worker_exit_keeps_preview_incomplete(self):
        failed_pack = self.root / 'worker-exits.zip'
        worker = preflight.FRAMEWORK + '/scripts/wave_lint_lib/betterleaks_worker.py'
        with zipfile.ZipFile(self.pack) as source, zipfile.ZipFile(failed_pack, 'w') as archive:
            for name in source.namelist():
                data = source.read(name)
                if name == worker:
                    # Keep the incoming worker client real. Only its child exits.
                    entry = data.rindex(b'if __name__ == "__main__":')
                    data = data[:entry] + b'if __name__ == "__main__":\n    raise SystemExit(2)\n'
                archive.writestr(name, data)
        self.local.write_text('[allowlist]\npaths=["^safe/"]\n')
        result = preflight.inspect_project_rules(self.root, failed_pack)
        self.assertEqual(result['status'], 'incomplete', result)
        self.assertFalse(result['complete'])

    def test_absent_and_allowlist_only_and_valid_custom_are_compatible(self):
        self.assertEqual(preflight.inspect_project_rules(self.root,self.pack)['status'],'not_applicable')
        for config in ('[allowlist]\npaths=["^safe/"]\n', '[[rules]]\nid="custom"\nregex="SYNTHETIC_OTHER"\nvalueGroup=0\nfilter="false"\n'):
            with self.subTest(config=config):
                self.assertEqual(self.inspect(config)['status'],'compatible')

    def test_old_fields_and_cel_are_rejected_with_safe_exact_location(self):
        for field, value in (('secretGroup','1'),('withinLines','3'),('filter','"secret.contains(\\\"example\\\")"')):
            with self.subTest(field=field):
                result=self.inspect(f'[[rules]]\nid="project-rule"\nregex="SYNTHETIC"\n{field}={value}\n')
                self.assertEqual(result['status'],'unsupported',result)
                self.assertEqual(result['issues'][0]['field'],field)
                self.assertEqual(result['issues'][0]['rule'],'project-rule')
                self.assertNotIn('example',str(result))
        result=self.inspect('filter="true"\n')
        self.assertEqual(result['issues'][0]['field'],'filter')

    def test_malformed_rule_ids_never_serialize_configuration_values(self):
        marker = 'SYNTHETIC_PRIVATE_SENTINEL_22QKY'
        for value in ('{private="' + marker + '"}', '["' + marker + '"]',
                      '42', 'true', '""'):
            with self.subTest(value=value):
                result = self.inspect(
                    f'[[rules]]\nid={value}\nregex="SYNTHETIC"\nsecretGroup=1\n')
                self.assertEqual(result['status'], 'unsupported')
                self.assertNotIn(marker, str(result))
                self.assertEqual(result['issues'][0], {
                    'file': preflight.PROJECT_RULES, 'field': 'id',
                    'code': 'invalid_rule_id', 'rule': 'rules[0]'})
                self.assertEqual(result['issues'][1]['rule'], 'rules[0]')

    def test_existing_runner_preview_and_preflight_refuse_before_mutation(self):
        self.local.write_text('[[rules]]\nid="local"\nregex="SYNTHETIC"\nsecretGroup=1\n')
        before=self.local.read_bytes(),self.installed.read_bytes()
        with contextlib.ExitStack() as stack:
            for name, value in (('_report_pending_upgrade',None),('_check_installed_review_plan_prompt',None),('_detect_dashboard',(False,None,None)),('_read_installed_revision','1.39.0'),('_read_zip_version','1.40.0')):
                stack.enter_context(patch.object(upgrade,name,return_value=value))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            self.assertEqual(upgrade.phase_dry_run(self.root,explicit_pack=self.pack),3)
            import upgrade_protocol
            import upgrade_lib
            stack.enter_context(patch.object(upgrade_protocol,'validate_feature_pack',return_value={}))
            stack.enter_context(patch.object(upgrade_protocol,'runner_compatibility',return_value='compatible'))
            stack.enter_context(patch.object(upgrade_lib,'read_upgrade_lock',return_value=None))
            with self.assertRaises(SystemExit) as raised:
                upgrade.phase_preflight(self.root,True,explicit_pack=self.pack,retained_recovery=True)
            self.assertEqual(raised.exception.code,3)
        self.assertEqual(before,(self.local.read_bytes(),self.installed.read_bytes()))

    def test_changed_project_during_preflight_and_failed_worker_are_incomplete(self):
        self.local.write_text('[policy]\nfalse_positive_confirmations_required=1\n')
        import subprocess_util
        with patch.object(subprocess_util,'run_with_tree_kill',side_effect=TimeoutError):
            result=preflight.inspect_project_rules(self.root,self.pack)
        self.assertEqual(result['status'],'incomplete')
        original=preflight._read_rules
        count=[0]
        def changed(path):
            result=original(path);count[0]+=1
            return result+b'\n# concurrent edit' if count[0]>1 else result
        with patch.object(preflight,'_read_rules',side_effect=changed):
            result=preflight.inspect_project_rules(self.root,self.pack)
        self.assertEqual(result['status'],'incomplete')
        self.assertEqual(result['issues'][0]['code'],'project_rules_changed')

    def test_staging_refuses_traversal_and_excess_without_writing_target(self):
        self.local.write_text('[policy]\nfalse_positive_confirmations_required=1\n')
        bad=Path(self.tmp.name)/'bad.zip'
        with zipfile.ZipFile(bad,'w') as archive:
            archive.writestr(preflight.FRAMEWORK+'/scripts/../../escape.py','raise RuntimeError()')
        self.assertEqual(preflight.inspect_project_rules(self.root,bad)['status'],'incomplete')
        self.assertFalse((self.root/'escape.py').exists())
        with patch.object(preflight,'MAX_STAGE_BYTES',1):
            self.assertEqual(preflight.inspect_project_rules(self.root,self.pack)['status'],'incomplete')

    def test_pack_missing_a_scanner_module_is_incomplete_not_installed_fallback(self):
        # The scanner imports scanner_skips, which the installed child does not bootstrap.
        missing=preflight.FRAMEWORK+'/scripts/scanner_skips.py'
        partial=Path(self.tmp.name)/'partial.zip'
        with zipfile.ZipFile(self.pack) as source, zipfile.ZipFile(partial,'w') as archive:
            names=source.namelist()
            self.assertIn(missing,names)
            for name in names:
                if name!=missing:
                    archive.writestr(name,source.read(name))
        config='[[rules]]\nid="custom"\nregex="SYNTHETIC_OTHER"\n'
        self.assertEqual(self.inspect(config)['status'],'compatible')
        import os
        for env in ({}, {'PYTHONPATH': str(SCRIPTS)}):
            with self.subTest(env=env), patch.dict(os.environ, env):
                self.local.write_text(config)
                result=preflight.inspect_project_rules(self.root,partial)
                self.assertEqual(result['status'],'incomplete',result)
                self.assertEqual(result['issues'][0]['code'],'incoming_validator_unavailable')

    def test_public_dry_run_distinguishes_validator_failure_from_unsupported_rules(self):
        marker = 'SYNTHETIC_PRIVATE_CHILD_STDERR'
        missing = self.root / 'unavailable.zip'
        with zipfile.ZipFile(self.pack) as source, zipfile.ZipFile(missing, 'w') as archive:
            for name in source.namelist():
                if name.endswith('/scanner_skips.py'):
                    continue
                data = source.read(name)
                if name.endswith('/wave_lint_lib/__init__.py'):
                    data += f"\nimport sys\nprint('{marker}', file=sys.stderr)\n".encode()
                archive.writestr(name, data)
        self.local.write_text('filter="true"\n')
        for pack, diagnosis, code in (
            (self.pack, 'scan_rules_incompatible', 'unsupported_global_filter'),
            (missing, 'scan_rules_validation_incomplete', 'incoming_validator_unavailable'),
        ):
            with self.subTest(pack=pack.name), contextlib.redirect_stderr(io.StringIO()) as errors, \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(upgrade.phase_dry_run(self.root, explicit_pack=pack), 3)
                message = errors.getvalue()
                self.assertIn(diagnosis, message)
                self.assertIn(code, message)
                self.assertNotIn(marker, message)
                self.assertEqual('Convert unsupported fields' in message, pack == self.pack)
                self.assertEqual(self.local.read_text(), 'filter="true"\n')

    def test_child_issue_projection_discards_arbitrary_values_at_both_boundaries(self):
        import subprocess_util
        marker = 'SYNTHETIC_CHILD_DETAIL'
        self.local.write_text('[allowlist]\npaths=["^safe/"]\n')
        issue = dict(code='worker_timeout', diagnostic=marker, field=marker, rule=marker, file=marker)
        child = dict(status='incomplete', complete=False, issues=[issue], detail=marker)
        proc = SimpleNamespace(returncode=0, stdout=json.dumps(child))
        with patch.object(subprocess_util, 'run_with_tree_kill', return_value=proc):
            result = preflight.inspect_project_rules(self.root, self.pack)
        self.assertEqual(result, {'status': 'incomplete', 'complete': False, 'issues_omitted': 0,
                                  'issues': [{'file': preflight.PROJECT_RULES, 'field': '$',
                                              'code': 'worker_timeout'}]})
        with patch.object(preflight, 'inspect_project_rules', return_value=child), \
                contextlib.redirect_stdout(io.StringIO()) as output, \
                contextlib.redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(upgrade.phase_dry_run(self.root, explicit_pack=self.pack), 3)
        self.assertIn('worker_timeout', errors.getvalue())
        self.assertNotIn(marker, output.getvalue() + errors.getvalue())

        for bad in (marker, {'code': marker}, {'code': [marker]}):
            with self.subTest(bad=bad):
                proc.stdout = json.dumps({**child, 'issues': [bad]})
                with patch.object(subprocess_util, 'run_with_tree_kill', return_value=proc):
                    result = preflight.inspect_project_rules(self.root, self.pack)
                self.assertEqual(result['status'], 'incomplete')
                self.assertEqual(result['issues'][0]['code'], 'validation_unavailable')
                self.assertNotIn(marker, str(result))

    def test_staged_import_path_drops_installed_and_inherited_scripts(self):
        import os
        staged=Path(self.tmp.name)/'staged'
        with patch.dict(os.environ,{'PYTHONPATH':os.pathsep.join([str(SCRIPTS),self.tmp.name])}), \
             patch.object(sys,'path',[str(SCRIPTS),self.tmp.name,*sys.path]):
            kept=preflight._staged_import_path(staged)
        self.assertEqual(kept[0],str(staged))
        real=lambda p: os.path.normcase(os.path.realpath(p))
        self.assertNotIn(real(SCRIPTS),[real(p) for p in kept[1:]])
        self.assertNotIn(real(self.tmp.name),[real(p) for p in kept[1:]])
        import json as stdlib_json
        self.assertIn(real(Path(stdlib_json.__file__).parents[1]),[real(p) for p in kept])


class ProjectRulesParseErrorTests(unittest.TestCase):
    """Change 22r96 (AC-2): a broken project rule file is named as such."""

    # Share the incoming-pack fixture without rerunning its tests.
    setUpClass = classmethod(IncomingScannerTests.setUpClass.__func__)
    tearDownClass = classmethod(IncomingScannerTests.tearDownClass.__func__)
    setUp = IncomingScannerTests.setUp
    inspect = IncomingScannerTests.inspect

    BROKEN = '[[rules]\nid="SYNTHETIC_PARSE_SENTINEL_22R96"\nregex="SYNTHETIC"\n'

    def assert_no_parser_or_file_text(self, result):
        text = str(result)
        for leaked in ('SYNTHETIC_PARSE_SENTINEL_22R96', 'regex', 'line 1', 'Expected', 'column'):
            self.assertNotIn(leaked, text)

    def inspect_root_in_process(self, project, framework='wavefoundryProfile="betterleaks-v2-8f376ff9"\n[[rules]]\nid="framework-fixture"\nregex="SYNTHETIC"\n'):
        self.local.write_text(project)
        self.installed.write_text(framework)
        # These in-process tests patch the live modules. Load the scanner while
        # its sibling scripts are on sys.path, before switching to the rules fixture.
        from wave_lint_lib import betterleaks_worker, secrets_validators
        self.addCleanup(betterleaks_worker.close_worker)
        with patch.object(sys, 'path', list(sys.path)):  # _inspect_root replaces sys.path.
            return preflight._inspect_root(self.root)

    def test_each_parser_or_configuration_outage_stays_incomplete(self):
        from wave_lint_lib import betterleaks_worker as worker
        original = worker.worker_request
        expected = ['parse_toml', 'parse_toml', 'configure']
        for fail_at in (0, 1, 2, None):
            calls = []

            def request(operation, *args, **kwargs):
                calls.append(operation)
                if len(calls) - 1 == fail_at:
                    raise worker.WorkerError('worker_timeout')
                return original(operation, *args, **kwargs)

            with self.subTest(fail_at=fail_at), patch.object(worker, 'worker_request', request):
                result = self.inspect_root_in_process('[allowlist]\npaths=["^safe/"]\n')
                self.assertEqual(calls, expected if fail_at is None else expected[:fail_at + 1])
                if fail_at is None:
                    self.assertEqual(result['status'], 'compatible')
                else:
                    self.assertEqual(result['status'], 'incomplete')
                    self.assertFalse(result['complete'])
                    code = 'worker_timeout' if fail_at == 2 else 'incoming_validator_unavailable'
                    self.assertEqual(result['issues'][0]['code'], code)

        bad = self.inspect_root_in_process('[allowlist]\npaths=123\n')
        self.assertEqual(bad['status'], 'unsupported')
        self.assertTrue(bad['complete'])
        self.assertEqual(bad['issues'][0]['code'], 'invalid_merged_configuration')

    def test_parse_error_is_named_by_both_entry_points_without_parser_text(self):
        result = self.inspect(self.BROKEN)
        self.assertEqual(result['issues'], [{'file': preflight.PROJECT_RULES, 'field': '$', 'code': 'project_rules_parse_error'}], result)
        self.assert_no_parser_or_file_text(result)
        child = self.inspect_root_in_process(self.BROKEN)
        self.assertEqual([i['code'] for i in child['issues']], ['project_rules_parse_error'], child)
        self.assertEqual(child['status'], result['status'])
        # An operator-fixable rule-file defect, not a validator outage.
        self.assertEqual(result['status'], 'unsupported', result)
        self.assert_no_parser_or_file_text(child)

    def test_other_worker_failures_and_a_broken_framework_file_keep_validator_unavailable(self):
        from wave_lint_lib import secrets_validators as scanner
        from wave_lint_lib import betterleaks_worker as live
        original = scanner._load_toml

        def project_timeout(path):
            if Path(path) == self.local:
                raise live.WorkerError('worker_timeout')
            return original(path)
        for raised in (project_timeout, lambda path: (_ for _ in ()).throw(live.WorkerError('worker_input_too_large')),
                       lambda path: (_ for _ in ()).throw(ValueError('configuration_size_limit')),
                       lambda path: (_ for _ in ()).throw(UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'x'))):
            with self.subTest(raised=raised), patch.object(scanner, '_load_toml', side_effect=raised):
                child = self.inspect_root_in_process('[[rules]]\nid="custom"\nregex="SYNTHETIC_OTHER"\n')
                self.assertEqual([i['code'] for i in child['issues']], ['incoming_validator_unavailable'], child)
        child = self.inspect_root_in_process('[[rules]]\nid="custom"\nregex="SYNTHETIC_OTHER"\n', framework='[[rules]\n')
        self.assertEqual([i['code'] for i in child['issues']], ['incoming_validator_unavailable'], child)
        broken = Path(self.tmp.name)/'broken-framework.zip'
        with zipfile.ZipFile(self.pack) as source, zipfile.ZipFile(broken, 'w') as archive:
            for name in source.namelist():
                archive.writestr(name, '[[rules]\n' if name.endswith('/scan-rules.toml') and '/scan/' not in name else source.read(name))
        self.local.write_text('[[rules]]\nid="custom"\nregex="SYNTHETIC_OTHER"\n')
        result = preflight.inspect_project_rules(self.root, broken)
        self.assertEqual([i['code'] for i in result['issues']], ['incoming_validator_unavailable'], result)

if __name__ == '__main__':
    unittest.main()
