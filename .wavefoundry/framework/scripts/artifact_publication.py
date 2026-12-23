"""Publish a completed decision or contract under the caller's lifecycle lock.

The page is authoritative. An interrupted index replacement is recoverable by
presenting the same draft. Never roll back a page another reader may have used.
"""
from __future__ import annotations

from datetime import date
from html import unescape
import os
from pathlib import Path
import re
from urllib.parse import quote, unquote

import contained_files
import lifecycle_id as ids
import record_paths
from change_doc_checklist import comment_visible_lines

_MAX_BYTES = 2 * 1024 * 1024
_ADR_SECTIONS = ("Context", "Decision", "Consequences", "Alternatives Considered")


def _read(root: Path, path: Path):
    return contained_files.read_contained(root, path, max_bytes=_MAX_BYTES, follow_links=False)


def _visible(text: str) -> list[str]:
    return comment_visible_lines(text.splitlines(), mask_literals_to_eof=True)


def _filled(text: str) -> bool:
    """Reject empty lists, placeholder words and unfilled template slots."""
    # Ignore numbering at any list depth, including inside a block quote.
    text = re.sub(r"\b\d+[.)](?=\s|$)|\[[ xX]\]", "", text)
    text = re.sub(r"<[^>]*>|\b(?:todo|tbd|fixme)\b", "", text, flags=re.I)
    return any(c.isalnum() for c in text)


def _validate(kind: str, markdown: str) -> tuple[str, str]:
    if not markdown or "\x00" in markdown or len(markdown.encode()) > _MAX_BYTES:
        raise ValueError("Supply a completed Markdown page of at most 2 MiB.")
    lines = _visible(markdown)
    prefix = "# <id>-adr — " if kind == "adr" else "# "
    if not markdown.startswith(prefix) or sum(line.startswith("# ") for line in lines) != 1:
        raise ValueError(f"Start the page with {prefix}Title.")
    title = lines[0][len(prefix):].strip()
    if (not title or len(title) > 200 or not title.isprintable()
            or re.search(r"[|\[\]<>\\*`]", title) or not _filled(title)):
        raise ValueError("Use a plain title of 1 to 200 characters without Markdown markup.")

    def field(key: str) -> str:
        values = [line[len(key):].strip() for line in lines if line.startswith(key)]
        if len(values) != 1 or not _filled(values[0]):
            raise ValueError(f"Provide exactly one completed {key} field.")
        return values[0]

    owner = field("Owner:")
    if not owner.isprintable() or owner.startswith(("[", "<")):
        raise ValueError("Supply the actual owner as plain text.")
    status = field("Status:")
    if not re.fullmatch(r"[a-z][a-z -]*", status):
        raise ValueError("Use one plain status.")
    verified = field("Last verified:")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", verified):
        raise ValueError("Use a YYYY-MM-DD verification date.")
    try:
        date.fromisoformat(verified)
    except ValueError:
        raise ValueError("Use a valid verification date.") from None

    sections: dict[str, list[str]] = {}
    current: list[str] = []
    for line in lines:
        if line.startswith("## "):
            current = sections.setdefault(line[3:].strip(), [])
        elif line.strip():
            current.append(line.strip())

    if kind == "adr":
        if status not in ("proposed", "accepted", "deprecated", "superseded"):
            raise ValueError("Use a decision status from the ADR template.")
        for name in _ADR_SECTIONS:
            body = "\n".join(sections.get(name, []))
            if name == "Consequences":
                for placeholder in ("**Positive:**", "**Negative / tradeoffs:**", "**Constraints imposed:**"):
                    body = body.replace(placeholder, "")
            if name == "Alternatives Considered":
                body = body.replace("| Alternative | Reason rejected |", "")
            if not _filled(body) or body.startswith(("What is the background", "What was decided")):
                raise ValueError(f"Complete the ADR section {name}.")
    else:
        # Seed 230 gives formatting instructions where the promise belongs.
        behavior = "\n".join(line for line in sections.get("Behavior", [])
                             if not line.startswith(("Use tables for:", "Use numbered lists for:",
                                                     "Use code blocks for:", "Use plain prose for:")))
        refs = re.findall(r"^(?:- )?(source|tests?):[ \t]*(.*)$",
                          "\n".join(sections.get("Evidence", [])), re.I | re.M)
        present = {key.lower().rstrip("s") for key, value in refs}
        if (not _filled(behavior) or present != {"source", "test"}
                or not all(_filled(value) for _, value in refs)):
            raise ValueError("Include Behavior and Evidence sections with Source: and Tests: references.")
    return title, status


def _check_folder(root: Path, folder: Path) -> None:
    directory = contained_files.open_contained_dir(root, folder, refuse_reparse=True)
    if directory is not None:
        os.close(directory)


def _matching_pages(paths, kind: str, slug: str) -> list[Path]:
    """Check identity collisions only for the candidate we would recover."""
    matches = []
    seen = set()
    duplicates = set()
    pattern = re.compile(rf"([0-9a-z]{{5,6}}-{kind}) ({ids._ARTIFACT_SLUG})")
    for path in paths:
        if kind == "contract" and path.stem.casefold() == slug:
            raise ValueError("An existing contract has this slug. Check its authority and update it in place.")
        if match := pattern.fullmatch(path.stem):
            if match[1] in seen:
                duplicates.add(match[1])
            seen.add(match[1])
            if match[2] == slug:
                matches.append(path)
    if any(path.stem.partition(" ")[0] in duplicates for path in matches):
        raise ValueError("Multiple pages share the requested identity. Confirm the authoritative page.")
    return matches


def _decision(root: Path, slug: str) -> tuple[Path, Path, list[Path]]:
    folder = ids._ADR_ROOT
    _check_folder(root, folder)
    paths = (folder / (stem + ".md") for stem in ids._md_stems(root / folder))
    return folder, folder / "README.md", _matching_pages(paths, "adr", slug)


def _decision_row(lines: list[str]) -> int:
    header = "| ADR | Title | Status |"
    if lines.count("## Index") != 1 or lines.count(header) != 1:
        raise ValueError("Use one ADR, Title, Status table under the Index heading.")
    pos = lines.index("## Index") + 1
    while pos < len(lines) and not lines[pos].strip():
        pos += 1
    if (pos + 1 >= len(lines) or lines[pos] != header
            or not re.fullmatch(r"\|(?: *:?-{3,}:? *\|){3}", lines[pos + 1])):
        raise ValueError("Check the ADR table header and separator before publishing.")
    pos += 2
    while pos < len(lines) and lines[pos].startswith("|"):
        pos += 1
    return pos


def _contract(root: Path, slug: str, collection: str) -> tuple[Path, Path, list[Path]]:
    folder = Path(collection)
    base = next((p for p in ids._CONTRACT_ROOTS if folder.is_relative_to(p)), None)
    if (base is None or collection != folder.as_posix()
            or any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", s) for s in folder.parts)
            or (base == Path("docs/specs") and len(folder.parts) > 2
                and folder.parts[2].lower() == "changes")):
        raise ValueError("Choose an existing contract collection under docs/architecture/contracts or docs/specs outside changes.")
    _check_folder(root, folder)
    indexes = []
    for parent in (folder, *folder.parents):
        candidate = parent / "index.md"
        try:
            (root / candidate).lstat()
        except FileNotFoundError:
            pass
        else:
            indexes.append(candidate)
        if parent == base:
            break
    if len(indexes) != 1:
        raise ValueError("Identify one contract index.md in the collection or its ancestors. Resolve ambiguity manually.")
    return folder, indexes[0], _matching_pages(ids.contract_paths(root), "contract", slug)


def _check_audience(root: Path, index: Path, page: Path) -> None:
    """Never add a public link to an excluded page or publish a private collection."""
    import techdocs_audit_lib as techdocs

    try:
        data, _ = _read(root, Path("mkdocs.yml"))
    except FileNotFoundError:
        return
    config_text = data.decode("utf-8-sig")
    config = techdocs.parse_mkdocs(config_text)
    patterns = config["exclude_docs"] or []
    # A scalar's trailing YAML comment can survive the lightweight parser.
    # In a literal block the same characters are data. Never guess which.
    if (not config["shape_ok"] or config["draft_docs_present"]
            or any("#" in pattern for pattern in patterns)
            or re.search(r"(?m)^(?:INHERIT|<<)\s*:", config_text)
            or techdocs.unsupported_patterns(patterns)):
        raise ValueError("Verify the unsupported publication boundary and link the page manually.")
    docs = Path(config["docs_dir"])
    if not all(p.is_relative_to(docs) for p in (index, page)):
        raise ValueError("Verify the publication root before linking this page manually.")
    if any(techdocs.excluded(p.relative_to(docs).as_posix(), patterns) for p in (index, page)):
        raise ValueError("Respect the publication exclusions. Verify the audience and link the page manually.")


def _index_update(raw: bytes, kind: str, identity: str, slug: str, title: str,
                  status: str, href: str, existing: bool) -> bytes:
    text = raw.decode()
    original = text.splitlines(keepends=True)
    lines = _visible(text)
    if kind == "adr":
        pos = _decision_row(lines)
        entry = f"| [{identity}]({href}) | {title} | {status} |"
    else:
        marker = "## Adding a contract"
        if lines.count(marker) != 1:
            raise ValueError("Use one visible Adding a contract heading in the contract index.")
        pos = lines.index(marker)
        while pos and not lines[pos - 1].strip():
            pos -= 1
        entry = f"- [{identity} · {title}]({href})"

    # A reference definition may be on a different line from its label.
    # Refuse ambiguous mentions instead of trying to rewrite custom Markdown.
    candidate = re.compile(rf"(?<![\w-]){re.escape(identity)}(?![\w-])"
                           rf"|(?<![\w-]){re.escape(slug)}\.md\b", re.I)
    found = False
    for i, line in enumerate(lines):
        plain = re.sub(r"`[^`]*`", "", line)
        if not candidate.search(unquote(unescape(re.sub(r"\\([^\w\s])", r"\1", plain)))):
            continue
        if (not existing or found or line != entry or i >= pos
                or (kind == "adr" and i <= lines.index("| ADR | Title | Status |"))):
            raise ValueError("Resolve the duplicate or conflicting index link before retrying.")
        found = True
    if found:
        return raw

    newline = "\r\n" if "\r\n" in text else "\n"
    prefix = "".join(original[:pos])
    if prefix and not prefix.endswith("\n"):
        prefix += newline
    if kind == "contract" and pos and not lines[pos - 1].startswith("- "):
        prefix += newline
    rendered = prefix + entry + newline + "".join(original[pos:])
    # Masking a multiline comment can make a line inside it appear blank.
    # Check the proposed insertion in context before publishing either file.
    if _visible(rendered).count(entry) != 1 or prefix.rfind("<!--") > prefix.rfind("-->"):
        raise ValueError("Resolve the hidden index insertion point before publishing.")
    result = rendered.encode()
    if len(result) > _MAX_BYTES:
        raise ValueError("The updated index would exceed 2 MiB. Maintain it manually.")
    return result


def publish(root: Path, kind: str, slug: str, markdown: str, *, mode: str = "dry_run",
            collection: str = "docs/architecture/contracts") -> dict:
    """Run under the MCP lifecycle lock for create. Preview takes no reservation."""
    try:
        return _publish(root, kind, slug, markdown, mode, collection)
    except UnicodeError:
        raise ValueError("Use UTF-8 for the draft and index.") from None
    except (record_paths.RecordLayoutInvalid, record_paths.RecordRootUnreadable):
        raise ValueError("Check the project's lifecycle record roots before publishing.") from None
    except OSError:
        raise ValueError("Check that the collection and index exist, are accessible and use no links. "
                         "Inspect the directory before retrying.") from None


def _publish(root: Path, kind: str, slug: str, markdown: str, mode: str, collection: str) -> dict:
    if mode not in ("dry_run", "create") or kind not in ("adr", "contract"):
        raise ValueError("Choose dry_run or create for an ADR or contract.")
    if len(slug) > 160 or not re.fullmatch(ids._ARTIFACT_SLUG, slug):
        raise ValueError("Use a kebab-case slug up to 160 characters.")
    title, status = _validate(kind, markdown)
    if kind == "adr":
        folder, index, matches = _decision(root, slug)
    else:
        folder, index, matches = _contract(root, slug, collection)
    if len(matches) > 1 or (matches and matches[0].parent != folder):
        raise ValueError("Resolve competing pages for this slug before publishing.")
    existing = bool(matches)
    if existing:
        page = matches[0]
    else:
        try:
            stem = ids.build_id(kind, slug, legacy=False, repo_root=root, commit=False)
        except ValueError:
            raise ValueError("Check the project's lifecycle ID configuration.") from None
        page = folder / (stem + ".md")
    body = ids.artifact_body(page.stem, markdown.encode())
    if len(body) > _MAX_BYTES:
        raise ValueError("The final page must fit within 2 MiB.")
    if existing and _read(root, page)[0] != body:
        raise ValueError("The existing page differs. Review and revise it in place.")
    identity = page.name.partition(" ")[0]
    href = quote(page.relative_to(index.parent).as_posix())
    _check_audience(root, index, page)
    raw, info = _read(root, index)
    updated = _index_update(raw, kind, identity, slug, title, status, href, existing)
    result = dict(id=identity, path=page.as_posix(), index_path=index.as_posix(),
                  link=href, created=False, index_updated=False, mode=mode, partial=False)
    if mode == "dry_run" or updated == raw:
        return result

    if not existing:
        ids._publish_artifact(root, folder, page.name, body)
        result["created"] = True
    try:
        if _read(root, page)[0] != body:
            raise ValueError("Page changed before indexing.")
        contained_files.write_contained_bytes(
            root, index, updated, no_links=True, expected_bytes=raw,
            expected_identity=(info.st_dev, info.st_ino))
    except (OSError, ValueError, RuntimeError):
        result.update(partial=True, error="Page publication preceded an index failure. "
                      "Check the page and index, then retry the identical request to repair the link.")
    else:
        result["index_updated"] = True
    return result
