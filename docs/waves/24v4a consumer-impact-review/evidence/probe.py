"""Run from the repository root. Python 3.11.4+ and the v1.57.0 Git tag are required."""
import io
import json
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

scripts = ".wavefoundry/framework/scripts"
tag = "v1.57.0"
assert subprocess.check_output(["git", "rev-parse", f"{tag}^{{commit}}"], text=True).strip() == (
    "ff63621e26f06066947d05e49d438efabd50e898"
)
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    source = subprocess.check_output(["git", "archive", tag, scripts])
    with tarfile.open(fileobj=io.BytesIO(source)) as archive:
        archive.extractall(root / "release", filter="data")
    sys.path.insert(0, str(root / "release" / scripts))
    from upgrade_wavefoundry import _extract_feature_members

    expected_path = ".wavefoundry/framework/VERSION"
    for label, path in [("D", "feature/" + expected_path), ("K", expected_path)]:
        pack = root / (label + ".zip")
        with zipfile.ZipFile(pack, "w") as archive:
            archive.writestr(zipfile.ZipInfo(path), b"fixture-payload")
            archive.writestr(zipfile.ZipInfo("__main__.py"), b"# runner")
        target = root / label
        target.mkdir()
        with zipfile.ZipFile(pack) as archive:
            assert archive.testzip() is None
            skipped = _extract_feature_members(archive, target)
        installed = {p.relative_to(target).as_posix(): p.read_text() for p in target.rglob("*") if p.is_file()}
        print(json.dumps({"archive": label, "skipped": skipped, "installed": installed}, sort_keys=True))
        assert installed == ({} if label == "D" else {expected_path: "fixture-payload"})
