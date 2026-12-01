"""Exercise the authored role-upgrade step and repeat rendering from the repo root."""
import argparse
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FRAMEWORK = Path(".wavefoundry/framework").resolve()
sys.path.insert(0, str(FRAMEWORK / "scripts"))
import render_agent_surfaces

BASELINE = "940e7b21"
PREFIX = "docs/agents/"
CASES = (
    (PREFIX + "implementer.md", "180-implement-spec", "Write comments for the next maintainer"),
    (PREFIX + "architecture-reviewer.md", "214-architecture-reviewer", "Compare contested ownership"),
    (PREFIX + "security-reviewer.md", "213-security-reviewer", "Check authority at the protected operation"),
    (PREFIX + "code-reviewer.md", "221-code-reviewer", "Review a new comment against its constraint"),
    ("docs/prompts/agents/security-reviewer.prompt.md", "213-security-reviewer", "Check authority at the protected operation"),
)
LOCAL_POLICY = "\nLocal policy: keep the independently approved maintenance window.\n"


def reconcile_role(target, name, seed, title):
    previous = subprocess.check_output(["git", "show", f"{BASELINE}:{name}"], text=True)
    destination = target / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(previous + LOCAL_POLICY, encoding="utf-8")

    revised = Path(name).read_text(encoding="utf-8")
    heading = f"### {title}\n\n"
    assert revised.count(heading) == 1
    body = revised.split(heading, 1)[1].split("\n\n", 1)[0]
    assert body in (FRAMEWORK / "seeds" / f"{seed}.prompt.md").read_text(encoding="utf-8")
    clause = heading + body + "\n\n"
    def without_date(text):
        return re.sub(r"(?m)^Last verified: [^\n]+$", "Last verified:", text)

    assert without_date(revised.replace(clause, "")) == without_date(previous)

    # Merge just the authored clause at the unique adjacent heading.
    anchor = revised.split(clause, 1)[1].splitlines()[0] + "\n"
    assert previous.count(anchor) == 1
    merged = destination.read_text(encoding="utf-8").replace(anchor, clause + anchor)
    assert merged.replace(clause, "") == previous + LOCAL_POLICY
    destination.write_text(merged, encoding="utf-8")
    return merged.encode("utf-8")


def prepare_ordinary(target):
    target.mkdir(parents=True, exist_ok=False)
    for directory in ("install", "seeds"):
        shutil.copytree(FRAMEWORK / directory, target / ".wavefoundry/framework" / directory)
    # Keep the old operator entry point. Only the packaged framework has been extracted.
    entry = "docs/prompts/upgrade-wavefoundry.prompt.md"
    for name in [entry, *(path for path, _, _ in CASES)]:
        previous = subprocess.check_output(["git", "show", f"{BASELINE}:{name}"], text=True)
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        local = previous if name == entry else previous + LOCAL_POLICY
        destination.write_text(local, encoding="utf-8")
    logs = target / ".wavefoundry/logs"
    logs.mkdir()
    changes = []
    for path in sorted((FRAMEWORK / "seeds").glob("*.md")):
        relative = path.relative_to(Path.cwd())
        prior = subprocess.check_output(["git", "show", f"{BASELINE}:{relative}"], text=True)
        current = path.read_text(encoding="utf-8")
        changes.extend(difflib.unified_diff(prior.splitlines(True), current.splitlines(True),
                                            fromfile=str(relative), tofile=str(relative)))
    (logs / "upgrade-seed-diffs.log").write_text("".join(changes), encoding="utf-8")


def verify_ordinary(target):
    observed = {}
    for name, seed, title in CASES:
        original = subprocess.check_output(["git", "show", f"{BASELINE}:{name}"], text=True)
        local = original + LOCAL_POLICY
        revised = (target / name).read_text(encoding="utf-8")
        matcher = difflib.SequenceMatcher(None, local.splitlines(True), revised.splitlines(True), autojunk=False)
        changes = [op for op in matcher.get_opcodes() if op[0] != "equal"]
        assert len(changes) == 1 and changes[0][0] == "insert", f"Unexpected project edits: {name}"
        seed_text = (target / ".wavefoundry/framework/seeds" / f"{seed}.prompt.md").read_text(encoding="utf-8")
        body = seed_text.split(f"### {title}\n\n", 1)[1].split("\n\n", 1)[0]
        assert revised.count(body) == 1, f"Missing or duplicated guidance: {name}"
        assert revised.count(LOCAL_POLICY) == 1, f"Changed project text: {name}"
        metadata = r"(?m)^(?:Owner|Role|Category|Status|Last verified): .+$"
        assert re.findall(metadata, local) == re.findall(metadata, revised), f"Changed metadata: {name}"
        observed[name] = revised.encode("utf-8")
    for _ in range(2):
        render_agent_surfaces.render_agent_surfaces(target)
        for name, expected in observed.items():
            assert (target / name).read_bytes() == expected, f"Rerender changed {name}"
    print(json.dumps({name: hashlib.sha256(data).hexdigest() for name, data in observed.items()}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--verify-ordinary", type=Path, help="Verify the five independently upgraded roles and render twice")
    modes.add_argument("--prepare-ordinary", type=Path, help="Create a disposable post-extraction upgrade target")
    args = parser.parse_args()
    if args.verify_ordinary:
        verify_ordinary(args.verify_ordinary)
        return
    if args.prepare_ordinary:
        prepare_ordinary(args.prepare_ordinary)
        return
    with tempfile.TemporaryDirectory(prefix="wave-role-upgrade-") as directory:
        target = Path(directory)
        for name in ("seeds", "install"):
            shutil.copytree(FRAMEWORK / name, target / ".wavefoundry/framework" / name)
        expected = {name: reconcile_role(target, name, seed, title) for name, seed, title in CASES}
        for _ in range(2):
            render_agent_surfaces.render_agent_surfaces(target)
            for name, content in expected.items():
                assert (target / name).read_bytes() == content, name
        print(json.dumps({name: hashlib.sha256(content).hexdigest() for name, content in expected.items()}, indent=2))


if __name__ == "__main__":
    main()
