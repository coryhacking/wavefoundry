"""Check a fresh installation against the exact candidate archive and its original links."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile

from guide_links import links_to

RECORDED_DIGEST = "01c155828b0f0a809bdbe380ef8d6a5b63c818abcde3d775ea86119a76644789"
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def canonical_text(page, text, root, directories):
    """Compare prose and destinations while allowing the necessary relative-link rewrites."""
    def resolve(match):
        location, _, anchor = unquote(match[2]).partition("#")
        target = page.parent / location if location else page
        assert target.is_file(), (page, target)
        target = target.resolve()
        if anchor:
            headings = re.findall(r"^#{1,6}\s+(.+)$", target.read_text(), re.M)
            slugs = {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in headings}
            assert anchor in slugs, (page, target, anchor)
        if target.parent in directories:
            name = "README.md" if target.name == "engineering-principles.md" else target.name
            destination = "guide/" + name
        else:
            destination = target.relative_to(root).as_posix()
        return f"[{match[1]}]({destination}#{anchor})"

    return LINK.subn(resolve, text)


def verify(archive, root, expected):
    with archive.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == expected
    source = root / ".wavefoundry/framework/docs"
    published = root / "docs/principles"
    rows = []
    with ZipFile(archive) as package:
        for page in sorted(source.glob("engineering-*.md")):
            archived = package.read(page.relative_to(root).as_posix())
            assert page.read_bytes() == archived, page
            name = "README.md" if page.name == "engineering-principles.md" else page.name
            installed = published / name
            before = canonical_text(page, archived.decode(), root, (source, published))
            after = canonical_text(installed, installed.read_text(), root, (source, published))
            assert before == after, installed
            rows.append((name, after[1], hashlib.sha256(installed.read_bytes()).hexdigest()))
        for relative in ("seeds/012-install-wavefoundry-phase-2.prompt.md",
                         "seeds/050-agent-entry-surface-bootstrap.prompt.md", "scripts/server.py"):
            path = root / ".wavefoundry/framework" / relative
            assert path.read_bytes() == package.read(path.relative_to(root).as_posix()), path

    assert len(rows) == 5 and sum(row[1] for row in rows) == 29
    entry = root / "AGENTS.md"
    assert links_to(entry, entry.read_text(), published / "README.md"), entry
    assert not (root / "docs/agents/principles").exists()
    config = json.loads((root / "docs/workflow-config.json").read_text())
    for role in ("wave-coordinator", "implementer", "qa-reviewer"):
        assert role in config["enabled_agent_roles"], role
        assert (root / "docs/agents" / (role + ".md")).is_file(), role
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--sha256", default=RECORDED_DIGEST, help="Trusted digest for an independently rebuilt archive")
    args = parser.parse_args()
    verify(args.archive, args.target.resolve(), args.sha256)
