"""Prepare a disposable, seeded predecessor for an ordinary packaged upgrade."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("incoming_zip", type=Path)
    args = parser.parse_args()
    repo = Path.cwd()
    scripts = repo / ".wavefoundry/framework/scripts"
    sys.path[:0] = [str(scripts), str(scripts / "tests")]
    from build_pack import build_zip
    from render_agent_surfaces import render_agent_surfaces
    from render_platform_surfaces import render_bin_launchers
    from test_docs_lint import DocsLintFixtureTests

    base = args.scratch.resolve()
    base.mkdir(parents=True, exist_ok=False)
    target = base / "target"
    prior_source = base / "old-src"
    prior_framework = prior_source / ".wavefoundry/framework"
    shutil.copytree(repo / ".wavefoundry/framework", prior_framework,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "test-cache*"))
    shutil.copy2(repo / "CHANGELOG.md", prior_source / "CHANGELOG.md")
    changes = {
        "engineering-principles.md": ("Count durable effects and inspect what callers see.",
                                      "Inspect the result of retrying."),
        "engineering-safe-retry.md": ("Check that a missing effect or duplicate would change the observation.",
                                      "Record the observation."),
    }
    for name, (new, old) in changes.items():
        source = prior_framework / "docs" / name
        text = source.read_text()
        assert text.count(new) == 1
        source.write_text(text.replace(new, old))
    archives = base / "previous"
    archives.mkdir()
    prior_zip = build_zip(archives, "1.57.0", "vcp0", framework_dir=prior_framework, update_manifest=False)

    shutil.move(DocsLintFixtureTests().copy_fixture(), target)
    with zipfile.ZipFile(prior_zip) as feature:
        feature.extractall(target)
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    manifest = target / "docs/prompts/prompt-surface-manifest.json"
    values = json.loads(manifest.read_text())
    values["framework_revision"] = "1.57.0+vcp0"
    manifest.write_text(json.dumps(values, indent=2) + "\n")
    upgrade = Path("docs/prompts/upgrade-wavefoundry.prompt.md")
    shutil.copyfile(repo / upgrade, target / upgrade)
    render_agent_surfaces(target)
    render_bin_launchers(target)

    guide = target / "docs/principles"
    guide.mkdir()
    for source in (target / ".wavefoundry/framework/docs").glob("engineering-*.md"):
        name = "README.md" if source.name == "engineering-principles.md" else source.name
        text = source.read_text().replace("(../seeds/", "(../../.wavefoundry/framework/seeds/")
        if source.name in changes:
            text = text.replace("Owner: Engineering", "Owner: Service maintainers")
            text += "\nPreserve the [service retention policy](retention.md).\n"
        (guide / name).write_text(text)
    (guide / "retention.md").write_text(
        "# Incident retention\n\nOwner: Service maintainers\nStatus: active\nLast verified: 2026-12-01\n\n"
        "Preserve case records for the project team.\n")
    root_doc = target / "AGENTS.md"
    root_doc.write_text("# Project instructions\n\n## Implementation principles\n\nRetain the local incident history.\n")
    carrier = target / "docs/prompts/implement-wave.prompt.md"
    lines = carrier.read_text().splitlines(keepends=True)
    carrier.write_text("".join(line for line in lines if "docs/principles/README.md" not in line)
                       + "\nRetain the service maintenance handoff.\n")
    incoming = args.incoming_zip.resolve()
    shutil.copy2(incoming, target / incoming.name)
    before = base / "before"
    before.mkdir()
    for path in [*guide.glob("*.md"), root_doc, carrier]:
        shutil.copyfile(path, before / path.name)
    print("Prior fixture:", prior_zip, hashlib.sha256(prior_zip.read_bytes()).hexdigest())
    print("Seeded target:", target)


if __name__ == "__main__":
    main()
