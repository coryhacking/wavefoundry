"""Inspect shipped guidance or prepare/verify a synthetic, customized post-extraction upgrade."""
import argparse
import difflib
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

from guide_links import links_to

FRAMEWORK = Path(".wavefoundry/framework").resolve()
SOURCES = ("engineering-principles.md", "engineering-safe-retry.md", "engineering-reusable-checks.md",
           "engineering-first-use.md", "engineering-design-change.md")
INDEX, RETRY, _, MISSING, _ = SOURCES
LOCAL = {
    INDEX: "\nSee the [local retention rule](target-policy.md) before approving a production change.\n",
    RETRY: "\nOur retained journal records the request identity for a recovery exercise.\n",
}
DELTAS = {
    INDEX: ("Count durable effects and inspect what callers see.", "Inspect the result of retrying."),
    RETRY: ("Check that a missing effect or duplicate would change the observation.", "Record the observation."),
}


def filename(name):
    return "README.md" if name == INDEX else name


def changed_source(name, current):
    if name not in DELTAS:
        return current
    new, old = DELTAS[name]
    assert current.count(new) == 1
    return current.replace(new, old)


def prepare(target):
    target.mkdir(parents=True, exist_ok=False)
    for directory in ("docs", "install", "seeds"):
        shutil.copytree(FRAMEWORK / directory, target / ".wavefoundry/framework" / directory)
    docs = target / "docs/principles"
    docs.mkdir(parents=True)
    log = []
    retained = target / ".wavefoundry/logs/pre-upgrade"
    retained.mkdir(parents=True)
    provenance = []
    for name in SOURCES:
        current = (FRAMEWORK / "docs" / name).read_text()
        prior = changed_source(name, current)
        if name != MISSING:
            local = prior.replace("(../seeds/", "(../../.wavefoundry/framework/seeds/") + LOCAL.get(name, "")
            if name in LOCAL:
                local = local.replace("Owner: Engineering", "Owner: Project maintainers")
            (docs / filename(name)).write_text(local)
        previous = retained / name
        previous.write_text(prior)
        digest = hashlib.sha256(previous.read_bytes()).hexdigest()
        provenance.append(f"Previous installed .wavefoundry/framework/docs/{name}: pre-upgrade/{name} sha256 {digest}")
    (docs / "target-policy.md").write_text("# Local retention\n\nKeep project approval history.\n")
    old_ref = "940e7b21"
    old_upgrade = "docs/prompts/upgrade-wavefoundry.prompt.md"
    (target / old_upgrade).parent.mkdir(parents=True)
    (target / old_upgrade).write_bytes(subprocess.check_output(["git", "show", f"{old_ref}:{old_upgrade}"]))
    for name in ("050-agent-entry-surface-bootstrap.prompt.md", "160-upgrade-wavefoundry.prompt.md"):
        source = ".wavefoundry/framework/seeds/" + name
        prior = subprocess.check_output(["git", "show", f"{old_ref}:{source}"], text=True)
        log.extend(difflib.unified_diff(prior.splitlines(True), (FRAMEWORK / "seeds" / name).read_text().splitlines(True),
                                        fromfile=source, tofile=source))
    logs = target / ".wavefoundry/logs"
    (logs / "reference-upgrade.txt").write_text("\n".join(provenance) + "\n")
    (logs / "upgrade-seed-diffs.log").write_text("".join(log))
    (target / "AGENTS.md").write_text("# Project instructions\n\n## Implementation Principles\n\nRespect local retention.\n")


def links(pages):
    count = 0
    for page in pages:
        for destination in re.findall(r"\[[^\]]+\]\(([^)]+)\)", page.read_text()):
            relative, _, anchor = destination.partition("#")
            owner = page.parent / relative
            assert owner.is_file(), (page, destination)
            if anchor:
                headings = re.findall(r"^#{1,6} (.+)$", owner.read_text(), re.M)
                slugs = {re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings}
                assert anchor in slugs, (page, destination)
            count += 1
    return count


def check_published(directory):
    assert all((directory / filename(name)).is_file() for name in SOURCES)
    page = (directory / filename(INDEX)).read_text()
    assert len(re.findall(r"^\| \[", page, re.M)) == 24
    print("Project guide links checked:", links(directory.glob("*.md")))


def verify_upgrade(target):
    docs = target / "docs/principles"
    check_published(docs)
    for name, addition in LOCAL.items():
        actual = (docs / filename(name)).read_text()
        assert addition.strip() in actual
        assert "Owner: Project maintainers" in actual
        assert DELTAS[name][0] in actual and DELTAS[name][1] not in actual
    assert (docs / "target-policy.md").read_text() == "# Local retention\n\nKeep project approval history.\n"
    root_carrier = target / "AGENTS.md"
    root_instructions = root_carrier.read_text()
    assert "Respect local retention." in root_instructions
    index = docs / filename(INDEX)
    assert links_to(root_carrier, root_instructions, index), "AGENTS.md must link to the published principles index"
    expected_new_page = (FRAMEWORK / "docs" / MISSING).read_bytes().replace(
        b"(../seeds/", b"(../../.wavefoundry/framework/seeds/")
    assert (docs / MISSING).read_bytes() == expected_new_page
    for name in SOURCES:
        data = (docs / filename(name)).read_bytes()
        print(filename(name), hashlib.sha256(data).hexdigest())


def check_distribution():
    sys.path.insert(0, str(FRAMEWORK / "scripts"))
    from build_pack import collect_files
    entries = {arcname for _, arcname in collect_files(FRAMEWORK)}
    for name in SOURCES:
        assert ".wavefoundry/framework/docs/" + name in entries
    local = Path("docs/principles")
    check_published(local)
    for name in SOURCES:
        reference = FRAMEWORK / "docs" / name
        def body(path):
            return re.sub(r"(?m)^Last verified: [^\n]+$", "Last verified:", path.read_text())
        assert body(reference).replace("(../seeds/", "(../../.wavefoundry/framework/seeds/") == body(local / filename(name))
    print("Pack guide links checked:", links(FRAMEWORK / "docs" / name for name in SOURCES))


def verify_install(target):
    local = target / "docs/principles"
    check_published(local)
    for name in SOURCES:
        canonical = (target / ".wavefoundry/framework/docs" / name).read_bytes()
        expected = canonical.replace(b"(../seeds/", b"(../../.wavefoundry/framework/seeds/")
        assert (local / filename(name)).read_bytes() == expected, name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", type=Path)
    mode.add_argument("--verify-upgrade", type=Path)
    mode.add_argument("--verify-install", type=Path)
    args = parser.parse_args()
    if args.prepare:
        prepare(args.prepare)
    elif args.verify_upgrade:
        verify_upgrade(args.verify_upgrade)
    elif args.verify_install:
        verify_install(args.verify_install)
    else:
        check_distribution()
