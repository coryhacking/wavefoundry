"""Exercise a trusted installed scanner caller with a selected incoming archive on POSIX."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

# The host still performs the real staging, child launch, parsing and nested scanner work.
# Substitute only Windows tilde expansion in the isolated Python child.
CHILD = """
import ntpath, pathlib, runpy, sys
native = pathlib.Path.expanduser
def expand(path):
    if not str(path).startswith('~'):
        return native(path)
    result = ntpath.expanduser(str(path))
    if result.startswith('~'):
        raise RuntimeError('Could not determine home directory.')
    return pathlib.Path(result)
pathlib.Path.expanduser = expand
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
"""
HOMES = {
    "profile": {"USERPROFILE": "C:/SyntheticProfile"},
    "drive": {"HOMEDRIVE": "D:", "HOMEPATH": "/SyntheticProfile"},
    "none": {},
}
MARKER = "WF24_SYNTHETIC_PRIVATE_CHILD_OUTPUT"


def probe(args):
    sys.path.insert(0, str(args.caller.resolve() / ".wavefoundry/framework/scripts"))
    import scanner_upgrade
    import subprocess_util
    import upgrade_wavefoundry

    actual_launch = subprocess_util.run_with_tree_kill
    child_keys = []

    def launch(argv, **kwargs):
        assert argv[1:3] == ["-I", "-B"], argv
        keys = set(kwargs["env"])
        assert keys <= {"LANG", "LC_ALL", "LC_CTYPE", "SystemRoot"}, keys
        child_keys.append(sorted(keys))
        if args.failed_child:
            program = f"import sys; sys.stderr.write({MARKER!r}); sys.exit(8)"
            argv = [*argv[:3], "-c", program]
        elif args.platform == "nt":
            argv = [*argv[:3], "-c", CHILD, *argv[3:]]
        return actual_launch(argv, **kwargs)

    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        local = root / "docs/scan-rules.toml"
        if args.rules != "absent":
            local.parent.mkdir()
            local.write_text("[policy]\nfalse_positive_confirmations_required=1\n"
                             if args.rules == "valid" else "[invalid")
        prior = local.read_bytes() if local.exists() else None
        parent_env = {"LANG": "C", "SystemRoot": "C:/Windows", "HOME": "/irrelevant",
                      "PYTHONPATH": "/ignored", "EXAMPLE_CREDENTIAL": "synthetic",
                      "WAVEFOUNDRY_TOOL_VENV": "/ignored", "WAVEFORGE_TOOL_VENV": "/ignored",
                      **HOMES[args.home]}
        # Changing the module's platform branch leaves host filesystem and process APIs intact.
        facade = SimpleNamespace(name=args.platform, environ=os.environ, path=os.path)
        output = io.StringIO()
        with (patch.dict(os.environ, parent_env, clear=True),
              patch.object(scanner_upgrade, "os", facade),
              patch.object(subprocess_util, "run_with_tree_kill", side_effect=launch),
              contextlib.redirect_stdout(output), contextlib.redirect_stderr(output)):
            if args.gate:
                result = upgrade_wavefoundry._check_project_scan_rules(root, args.archive.resolve())
            else:
                result = scanner_upgrade.inspect_project_rules(root, args.archive.resolve())
        assert prior == (local.read_bytes() if local.exists() else None)
        assert MARKER not in str(result) + output.getvalue()
    print(json.dumps({"result": result, "child_environment_keys": child_keys,
                      "operator_message": output.getvalue().strip()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caller", type=Path, help="Root with trusted installed .wavefoundry/framework")
    parser.add_argument("archive", type=Path, help="Independently verified incoming archive")
    parser.add_argument("--platform", choices=("nt", "posix"), default="nt")
    parser.add_argument("--home", choices=HOMES, default="none")
    parser.add_argument("--rules", choices=("valid", "invalid", "absent"), default="valid")
    parser.add_argument("--failed-child", action="store_true")
    parser.add_argument("--gate", action="store_true", help="Use the upgrade's operator-diagnostic gate")
    probe(parser.parse_args())
