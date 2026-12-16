"""Retire the pre-2608i investigation surfaces before a full render."""

from datetime import date
import errno
import hashlib
import os
from pathlib import Path
import re
import stat

import contained_files

_ROLE = "docs/agents/guru.md"
LEGACY_CODEX = ".codex/skills/auto-guru/SKILL.md"
_TARGET = "docs/agents/investigator.md"
_NATIVE = {
    ".claude/agents/guru.md": ".claude/agents/investigator.md",
    ".cursor/rules/auto-guru.mdc": ".cursor/rules/auto-investigate.mdc",
    **{
        f".{host}/skills/wf-guru/SKILL.md": f".{host}/skills/wf-investigate/SKILL.md"
        for host in ("agents", "claude", "codex")
    },
}

# Whole LF files from the committed tree and the pre-rename 25y1c render.
# In particular, neither a matching description nor a recognizable tool list
# proves ownership of the surrounding host file.
_SKILL = "1191f7205ae0ca8a8f894aa7fa61224e874764d96c878a0b12896af6bba760a5"
_SHIPPED = {
    # Pre-namespace Codex versions from 07e9dd17 through 3870201b.
    LEGACY_CODEX: {
        "fdb313e8ee3df4d83a698a0e98e85df26d5b496dc8b1ad955321f58a7727d945",
        "b44ef26a9f8cf5b204bd08f0df331801a3bff1ecba8460d381044638f9ef8993",
        "21692f5b50f312742da5af95115a9e32ed00c1c568b6e5cceceb89292c9941f0",
        "84707ba7f9f22007621dcfbd26664b684138cd11b2fc326c97787a9329f256be",
        "4d1d22f7386a4312d08b9e0d30a1c038911cfb7b833ea748919f8876abd4f5bf",
        "314ca2c2a0fde8ec482a1f5573617abc587cc877e50b9356977ec14f513bf17d",
    },
    _ROLE: {"31797840f7422f1393fa1f4abcba29bda7b94d10fe35d5dd9453ec2042319889"},
    ".claude/agents/guru.md": {
        "82f83d5ccf0b34776f3b8df5452081d9a7eec9b9da0d1de2a034133972ee3a37",
        "cbc943959af45bc6066ec87e70634cb2c34f1a57f4d5cc3e8ef33f087a5793cc",
    },
    ".cursor/rules/auto-guru.mdc": {
        "6fafeb2a7aae0c41a06189d9c93c33fa2fdc1ac4b03f9c76d51c65aaf4d00bbc",
    },
    ".agents/skills/wf-guru/SKILL.md": {_SKILL},
    ".claude/skills/wf-guru/SKILL.md": {
        _SKILL,
        "b58c1bfc6a11dae35a2e2e15287bb1ace78dd7ac74f1b2ae829db8e147837540",
    },
    ".codex/skills/wf-guru/SKILL.md": {
        "ec70232fcf24db89449a1912dc4c872c8a045dbd221e36ffcdfc584954a0b570",
    },
}


def _blocked(rel: str, reason: str) -> RuntimeError:
    return RuntimeError(
        f"Investigator migration blocked at {rel} ({reason}). Back up local edits, "
        "move conflicting files outside discovery paths and keep custom guidance "
        "in AGENTS.md outside generated blocks. Restore shipped sources and rerun "
        "the full render. Verify tool restrictions before enabling the host."
    )


def _read(root: Path, rel: str) -> tuple[bytes, os.stat_result] | None:
    try:
        return contained_files.read_contained(
            root, root / rel, max_bytes=contained_files.DEFAULT_MAX_BYTES, follow_links=False
        )
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise _blocked(rel, "unreadable, linked or non-regular path") from exc


def _digest(rel: str, data: bytes) -> str:
    lf = data.replace(b"\r\n", b"\n")
    if rel == _ROLE:
        # Only the installation date varies. Compare against the shipped date
        # without changing the actual role bytes that will be migrated.
        match = re.search(rb"^Last verified: (\d{4}-\d{2}-\d{2})$", lf, re.M)
        if match:
            try:
                date.fromisoformat(match[1].decode("ascii"))
            except ValueError:
                pass
            else:
                lf = lf[:match.start(1)] + b"2026-11-30" + lf[match.end(1):]
    return hashlib.sha256(lf).hexdigest()


def _rewrite(data: bytes) -> bytes:
    return (data.replace(b"Shortcut: **`Guru`**", b"Shortcut: **`Investigate`**")
            .replace(b"say **Guru**", b"say **Investigate**")
            .replace(b"auto-Guru", b"auto-Investigate")
            .replace(b"Role: guru", b"Role: investigator")
            .replace(b"a Guru", b"an Investigator")
            .replace(b"Guru", b"Investigator"))


# Exact heading + line pairs from docs/agents/guru.md at 652692d4^.
# Only these shipped lines are safe to translate inside a project-edited body.
_ROLE_LINES = {
    "8149d4c89cc7c1cc909e10c0a7c60485b3254486f5ec1cedec868b49a1816955",  # L11
    "43861a02712ecb03f899b0cbccaee596fa5984795cabb0c534bb4420978642dd",  # L15
    "7e49b1b0efab262f566318402045d634f9de4e1b1a69a03e5287908b3f6a97e7",  # L19
    "10d6eab614cb83c167cf978ca4be8f81d3887fda76332ce3860c210cec7a3722",  # L21
    "2058f70520222bc08bf1d44035dcf8e7953ba4b4be7a3cdef13180ba0051f17e",  # L27
    "58a1fa99b24a03fc0505d9186f63e25ef7b0569c2a77d3ed3a82907a649be790",  # L29
    "7d4e47afa85e6dee19d492c2bc364ee4cf85bd5c4e177af1521d43fbe7d6047f",  # L36
    "044c8cdbbe6c827d837c8876bdd1f408eea497f1caf26960276e355969016075",  # L580
    "36daa882b583152303aef57b84a5896a1fdddecf08d697d54e7b3d3cdc8574fa",  # L603
    "682223f9e8b1a915180302aa779a97f42db79e02eeaa4ea16b1da89cb7838a4c",  # L607
    "16269ad8315b2e83ce7026e4bf42043a9f0edaba4d8493acfb7017f07ae3e267",  # L630
    "e27981d1690c22be5261a2aeff1599101b2368c9ab00d411793a22338965595d",  # L655
    "26bc88305cfc6cbbd27239642d588ae81098c101e847f1e9212455756d0f852e",  # L658
    "3740d87db9255f956b78c18e2b07afb8e19683d122dcfbcd5ac0264e59020c09",  # L763
    "0d7e11afe22d6828a172ebaa4f8cd0663f6fb6236f6f02906e4ca8c125eecf43",  # L780
    "baa43ec64be9868ea2c6624286248eb0ee2b5ea08a801dabfa6c5d1a6afc1fc9",  # L784
    "d77343763a36e38806f46612aa6f73a2339b22dd043f83aa2e4d7036d49d7c10",  # L806
    "5c797b4786c8737e106fb97a7e1e9b1e779cc432f9025d1f09f1854d843ad2ec",  # L836
}


_ROLE_SECTIONS = {
    b'## Discovery Documentation',
    b'## Edge Case Detection',
    b'## External Lookup',
    b'## Incident Documentation',
    b'## Operator Q&A',
    b'## Purpose',
    b'## Usage by Other Agents',
    b'## When agents should route questions to me',
    b'## Write Permissions',
    b'### Architecture write-up escalation (deep technical questions)',
    b'### Planning and implementation agents',
    b'### Reviewer agents',
}


def _custom_role(data: bytes) -> bytes:
    """Recognize the shipped role header and retain project prose byte for byte."""
    refusal = _blocked(_ROLE, "unrecognized or ambiguous role")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise refusal from exc
    if b"\0" in data or b"\r" in data.replace(b"\r\n", b"\n"):
        raise refusal
    lines = data.splitlines(keepends=True)
    header = b"\n".join(line.rstrip(b"\r\n") for line in lines[:9])
    match = re.fullmatch(
        rb"# Guru\n\nOwner: [^\n]+\nStatus: active\nRole: guru\nCategory: specialist\n"
        rb"Last verified: (\d{4}-\d{2}-\d{2})\n\nShortcut: \*\*`Guru`\*\* \| MCP tool: \*\*`code_ask`\*\*",
        header,
    )
    if not match:
        raise refusal
    try:
        date.fromisoformat(match[1].decode("ascii"))
    except ValueError as exc:
        raise refusal from exc
    for index in (0, 4, 8):
        lines[index] = _rewrite(lines[index])

    section = b""
    headings = set()
    seen = set()
    fence = None
    for index in range(9, len(lines)):
        line = lines[index].rstrip(b"\r\n")
        if fence:
            if line.strip().rstrip(fence[:1]) == b"" and len(line.strip()) >= len(fence):
                fence = None
            continue
        opening = re.match(rb" {0,3}(`{3,}|~{3,})", line)
        if opening:
            fence = opening[1]
            continue
        if line.startswith((b"# ", b"Role:", b"Shortcut:")):
            raise refusal
        if line.startswith(b"##"):
            section = line
            if section in headings and section in _ROLE_SECTIONS:
                raise refusal
            headings.add(section)
        if b"Guru" in line:
            digest = hashlib.sha256(section + b"\n" + line).hexdigest()
            if digest in _ROLE_LINES:
                if digest in seen:
                    raise refusal
                seen.add(digest)
                lines[index] = _rewrite(lines[index])
    if not seen:
        raise refusal
    return b"".join(lines)


def legacy_codex_bytes(root: Path) -> bytes | None:
    from render_agent_surfaces import _collision_path, has_declared_skill_marker

    # A declared extension owns its own collision and orphan lifecycle.
    if _collision_path(LEGACY_CODEX):
        return None
    source = _read(root, LEGACY_CODEX)
    if source is None:
        return None
    if has_declared_skill_marker(source[0].decode("utf-8", errors="replace")):
        return None
    if _digest(LEGACY_CODEX, source[0]) not in _SHIPPED[LEGACY_CODEX]:
        raise _blocked(LEGACY_CODEX, "custom or unrecognized skill")
    return source[0]


def migrate_investigator(root: Path, *, dry_run: bool = False) -> list[str]:
    """Preflight the entire rename, leaving native replacements to the renderer."""
    legacy_codex_bytes(root)
    replacement = None
    sources = {}
    folders = {}
    for rel in (*_NATIVE, _ROLE):
        source = _read(root, rel)
        if source is None:
            continue
        shipped = _digest(rel, source[0]) in _SHIPPED[rel]
        if rel == _ROLE:
            replacement = _rewrite(source[0]) if shipped else _custom_role(source[0])
        elif not shipped:
            raise _blocked(rel, "custom or unrecognized file")
        if rel.endswith("/SKILL.md"):
            try:
                folder = (root / rel).parent.lstat()
            except OSError as exc:
                raise _blocked(rel, "cannot verify skill folder") from exc
            folders[rel] = (folder.st_dev, folder.st_ino)
        sources[rel] = source
    if not sources:
        return []

    for target in _NATIVE.values():
        if _read(root, target) is not None:
            raise _blocked(target, "destination already exists")
    existing = _read(root, _TARGET)
    if existing is not None and existing[0] != replacement:
        raise _blocked(_TARGET, "conflicting role")

    if dry_run:
        return list(sources)

    # Import lazily because the full renderer calls this migration. Reuse its
    # exclusive publication and byte/identity checks at the removal boundary.
    from render_agent_surfaces import _remove_judged_entry, _write_move_target

    written = []
    # The role is last. An interruption leaves either the old role or its
    # exact translated copy alongside it, until the last unlink succeeds.
    for rel, (data, info) in sources.items():
        if rel == _ROLE and existing is None:
            _write_move_target(root / _TARGET, replacement, root=root, mode=stat.S_IMODE(info.st_mode))
            written.append(_TARGET)
        path = Path(rel)
        try:
            refusal = _remove_judged_entry(
                root, path.parent.parts, path.name, (info.st_dev, info.st_ino),
                directory=False, expected_content=data, parent_identity=folders.get(rel),
            )
        except OSError as exc:
            raise _blocked(rel, "could not remove original") from exc
        if refusal:
            raise _blocked(rel, "original changed during migration")
        written.append(rel)
        if rel in folders:
            # rmdir is deliberately nonrecursive. Any project files, including
            # ones added during migration, keep the folder alive.
            try:
                refusal = _remove_judged_entry(
                    root, path.parent.parent.parts, path.parent.name, folders[rel], directory=True
                )
            except OSError as exc:
                if exc.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                    raise _blocked(rel, "could not retire skill folder") from exc
            else:
                if not refusal:
                    written.append(path.parent.as_posix())
    return written
