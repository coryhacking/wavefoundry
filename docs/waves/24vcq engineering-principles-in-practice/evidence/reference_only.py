"""Exercise ordinary reference-only reconciliation with and without retained prior input."""
import argparse
import difflib
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

from guide_links import links_to

FRAME = Path(".wavefoundry/framework").resolve()
sys.path[:0] = [str(FRAME / "scripts/tests"), str(FRAME / "scripts")]
from test_vocabulary_prompt_names import _drive, _Trees, build_fresh_target
from upgrade_wavefoundry import _compute_seed_diffs

RETRY = "engineering-safe-retry.md"
OLD = "Record the observation."
NEW = "Check that a missing effect or duplicate would change the observation."
LOCAL = "\nThe project keeps recovery records with its incident handoff.\n"
CARRIER = "docs/prompts/implement-parcel.prompt.md"
SUFFIX = "\nPreserve the project’s maintenance handoff before dispatching a worker.\n"
PREFIX = ".wavefoundry/framework/"
GUIDES = Path("docs/principles")


def prepare(root, retained):
    _, profiled, _ = _Trees.get()
    build_fresh_target(root)
    jobs = [{"action": key, "root": str(root)} for key in ("render", "ensure_manifest", "render")]
    for result in _drive(profiled, jobs)[0]:
        assert "error" not in result, result
    installed = root / PREFIX
    for directory in ("docs", "seeds", "install"):
        shutil.copytree(FRAME / directory, installed / directory, dirs_exist_ok=True)
    carrier = root / CARRIER
    lines = carrier.read_text().splitlines(keepends=True)
    instruction = [line for line in lines if "docs/principles/README.md" in line]
    assert len(instruction) == 1, carrier
    carrier.write_text("".join(line for line in lines if line not in instruction) + SUFFIX)
    assert not (root / "docs/prompts/implement-wave.prompt.md").exists()
    public = root / "docs/prompts/upgrade-wavefoundry.prompt.md"
    public.write_bytes(Path("docs/prompts/upgrade-wavefoundry.prompt.md").read_bytes())
    (root / "AGENTS.md").write_text("# Project instructions\n\n## Implementation Principles\n\nRespect project retention before an incident handoff.\n")
    guides = root / GUIDES
    guides.mkdir(parents=True)
    for guide in sorted((installed / "docs").glob("engineering-*.md")):
        text = guide.read_text()
        name = "README.md" if guide.name == "engineering-principles.md" else guide.name
        if guide.name == RETRY:
            assert NEW in text
            text = text.replace(NEW, OLD)
            guide.write_text(text)
            text = text.replace("Owner: Engineering", "Owner: Incident maintainers") + LOCAL
        (guides / name).write_text(text.replace("(../seeds/", "(../../.wavefoundry/framework/seeds/"))
    optional = root / "docs/agents/architecture-reviewer.md"
    if optional.exists():
        optional.unlink()
    inputs = root.parent / (root.name + "-inputs")
    inputs.mkdir()
    archive = inputs / "incoming.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
        for source in (FRAME / "seeds").rglob("*.md"):
            out.write(source, PREFIX + source.relative_to(FRAME).as_posix())
        for source in (FRAME / "docs").glob("engineering-*.md"):
            out.write(source, PREFIX + source.relative_to(FRAME).as_posix())
    assert _compute_seed_diffs(root, archive) == []
    assert not (root / ".wavefoundry/logs/upgrade-seed-diffs.log").exists()
    log = root / ".wavefoundry/logs"
    log.mkdir(parents=True, exist_ok=True)
    if retained:
        # Preserve actual installed bytes before the fixture advances the framework docs.
        saved = log / "pre-upgrade" / RETRY
        saved.parent.mkdir()
        shutil.copyfile(installed / "docs" / RETRY, saved)
        digest = hashlib.sha256(saved.read_bytes()).hexdigest()
        (log / "reference-upgrade.txt").write_text(
            f"Prior installed {PREFIX}docs/{RETRY} retained at {saved.relative_to(root)} before extraction. sha256 {digest}\n")
    with zipfile.ZipFile(archive) as inp:
        for source in (FRAME / "docs").glob("engineering-*.md"):
            member = PREFIX + "docs/" + source.name
            (root / member).write_bytes(inp.read(member))
    (inputs / "retry-before.md").write_bytes((guides / RETRY).read_bytes())
    (inputs / "carrier-before.md").write_bytes(carrier.read_bytes())
    print(root, "0 changed seeds", "retained prior input" if retained else "no prior input")


def verify(root, retained):
    inputs = root.parent / (root.name + "-inputs")
    before = (inputs / "retry-before.md").read_text()
    actual = (root / GUIDES / RETRY).read_text()
    assert actual == (before.replace(OLD, NEW) if retained else before)
    carrier = (root / CARRIER).read_text()
    old = (inputs / "carrier-before.md").read_text()
    assert SUFFIX in carrier
    guide = root / GUIDES / "README.md"
    assert links_to(root / CARRIER, carrier, guide), CARRIER
    deltas = difflib.SequenceMatcher(None, old.splitlines(True), carrier.splitlines(True), autojunk=False)
    assert all(tag in {"equal", "insert"} for tag, *_ in deltas.get_opcodes())
    assert not (root / "docs/prompts/implement-wave.prompt.md").exists()
    assert not (root / "docs/agents/architecture-reviewer.md").exists()
    entry = (root / "AGENTS.md").read_text()
    assert "Respect project retention before an incident handoff." in entry
    assert links_to(root / "AGENTS.md", entry, guide), "AGENTS.md"
    manifest = json.loads((root / "docs/prompts/prompt-surface-manifest.json").read_text())
    assert manifest["prompt_names"]["implement-wave"] == "implement-parcel"
    assert (root / PREFIX / "seeds/214-architecture-reviewer.prompt.md").is_file()
    print(root, RETRY, hashlib.sha256(actual.encode()).hexdigest(), CARRIER, hashlib.sha256(carrier.encode()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["prepare", "verify"])
    parser.add_argument("root", type=Path)
    parser.add_argument("--retained", action="store_true")
    args = parser.parse_args()
    (prepare if args.operation == "prepare" else verify)(args.root.resolve(), args.retained)
