"""Retire the pre-2608i investigation surfaces before a full render."""

from datetime import date
import errno
import hashlib
import os
from pathlib import Path
import re
import stat
import sys

import contained_files
import vocabulary_profile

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
# Stock output of render_agent_surfaces at 5852e869. Only these whole files
# have verified shortcut variants. Older hashes below remain exact matches.
_PRE_RENAME = {
    ".claude/agents/guru.md": "82f83d5ccf0b34776f3b8df5452081d9a7eec9b9da0d1de2a034133972ee3a37",
    ".cursor/rules/auto-guru.mdc": "6fafeb2a7aae0c41a06189d9c93c33fa2fdc1ac4b03f9c76d51c65aaf4d00bbc",
    ".agents/skills/wf-guru/SKILL.md": _SKILL,
    ".claude/skills/wf-guru/SKILL.md": _SKILL,
    ".codex/skills/wf-guru/SKILL.md": "ec70232fcf24db89449a1912dc4c872c8a045dbd221e36ffcdfc584954a0b570",
}
_SHIPPED = {
    **{rel: {digest} for rel, digest in _PRE_RENAME.items()},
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
}
_SHIPPED[".claude/agents/guru.md"].add("cbc943959af45bc6066ec87e70634cb2c34f1a57f4d5cc3e8ef33f087a5793cc")
_SHIPPED[".claude/skills/wf-guru/SKILL.md"].add("b58c1bfc6a11dae35a2e2e15287bb1ace78dd7ac74f1b2ae829db8e147837540")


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


def _active_shortcuts() -> tuple[str, ...]:
    return tuple(vocabulary_profile.shortcut(key) for key in
                 ("plan-change", "implement-wave", "close-wave", "prepare-wave"))


def _historical_shortcuts(rel: str, lf: bytes, shortcuts: tuple[str, ...]) -> bytes:
    """Reverse only the exact lifecycle list rendered for a known vocabulary."""
    def clause(plan, implement, close, prepare):
        if rel == ".cursor/rules/auto-guru.mdc":
            return f"(**{plan}**, **{implement}**, **{close}**, etc.).".encode()
        extra = f", {prepare}" if rel == ".claude/agents/guru.md" else ""
        return f"({plan}, {implement}, {close}{extra}, etc.).".encode()

    stock = clause("Plan spec", "Implement wave", "Close wave", "Prepare wave")
    # The departing profile can differ from the installed one. Never infer
    # arbitrary shortcut text from the native file that would be deleted.
    for variant in (
        clause("Plan wave doc", "Implement wave", "Close wave", "Prepare wave"),
        clause("Plan task", "Implement parcel", "Close parcel", "Prepare batch"),
        clause(*shortcuts),
    ):
        if variant != stock and variant in lf:
            canonical = lf.replace(variant, stock, 1)
            if hashlib.sha256(canonical).hexdigest() == _PRE_RENAME[rel]:
                return canonical
    return lf


def _digest(rel: str, data: bytes, shortcuts: tuple[str, ...] = ()) -> str:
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
    elif hashlib.sha256(lf).hexdigest() not in _SHIPPED[rel]:
        # Discard blank suffix lines only. Spaces on the last content line
        # can be significant in Markdown or YAML.
        lines = lf.split(b"\n")
        while lines and not lines[-1].strip(b" \t"):
            lines.pop()
        lf = b"\n".join(lines) + b"\n"
        if rel in _PRE_RENAME:
            lf = _historical_shortcuts(rel, lf, shortcuts or _active_shortcuts())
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


_FIELDS = {
    b"Owner": rb"\S.*",
    b"Status": rb"active",
    b"Role": rb"guru",
    b"Category": rb"specialist",
    b"Last verified": rb"\d{4}-\d\d-\d\d",
    b"Shortcut": rb"\*\*`Guru`\*\*\s*\|\s*MCP tool\s*:\s*\*\*`code_ask`\*\*",
}
_FIELD = re.compile(rb" {0,3}(" + b"|".join(_FIELDS) + rb")[ \t]*:[ \t]*(.*)", re.I)
_REFERENCE = re.compile(
    rb"(?<![\w-])(?:wf-guru|auto-guru|docs/agents/guru\.md|`guru`|\*\*guru\*\*|"
    rb"(?:say|ask|invoke|run|use|call|route to) guru)(?![\w-])", re.I
)


def _mask_multiline_examples(paragraph: list[str]) -> list[str]:
    """Exclude literal text between matching backtick runs across soft breaks."""
    ticks = [(i, m.start(), m.end()) for i, line in enumerate(paragraph)
             for m in re.finditer(r"`+", line)]
    following = {}
    pairs = {}
    for position in reversed(range(len(ticks))):
        _, start, end = ticks[position]
        width = end - start
        if width in following:
            pairs[position] = following[width]
        following[width] = position
    position = 0
    while position < len(ticks):
        if position not in pairs:
            position += 1
            continue
        first, start, _ = ticks[position]
        position = pairs[position] + 1
        last, _, end = ticks[position - 1]
        if first != last:
            paragraph[first] = paragraph[first][:start]
            for i in range(first + 1, last):
                paragraph[i] = ""
            paragraph[last] = " " * end + paragraph[last][end:]
    return paragraph


def _visible_role_lines(body: list[str]) -> list[str]:
    """Scan examples in their enclosing block before interpreting role fields."""
    from change_doc_checklist import _closes_fence, _fence_opener, comment_visible_lines

    visible = []
    fence = None
    in_comment = False
    # A list continuation is indented relative to its item's text column.
    # Dedenting out of the item also terminates its literal blocks.
    columns = [0]
    for index, original in enumerate(body):
        if index < len(visible):
            continue  # already scanned as part of a multi-line code span
        visible.append("")
        line = original.expandtabs(4)
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        while indent < columns[-1]:
            columns.pop()
            fence = None
            in_comment = False
        rest = line[columns[-1]:]
        if fence:
            if _closes_fence(rest, *fence):
                fence = None
            continue
        if not in_comment:
            while marker := re.match(r" {0,3}(?:[-+*]|[0-9]{1,9}[.)]) +", rest):
                columns.append(columns[-1] + marker.end())
                rest = rest[marker.end():]
            if rest.startswith("    ") or rest.lstrip().startswith(">"):
                continue
            fence = _fence_opener(rest)
            if fence:
                continue
        if in_comment or "<!--" in original or "`" in rest:
            # Let the shared scanner handle code spans and multiple comments.
            # The probe tells us whether this comment continues to the next
            # line, even when its closing delimiter is indented like code.
            prefix = "<!--" if in_comment else ""
            paragraph = [prefix + original]
            # Backtick spans can cross soft breaks. Keep them together, but
            # never pair ticks across a new block or a dedent out of the item.
            if not in_comment and "`" in rest and not rest.lstrip().startswith(("#", "<!--")):
                for j in range(index + 1, len(body)):
                    continuation = body[j].expandtabs(4)
                    if not continuation.strip() or not continuation.startswith(" " * columns[-1]):
                        break
                    content = continuation[columns[-1]:]
                    if (_fence_opener(content) or re.match(
                            r"^ *(?:>|<!--|#{1,6}(?: |$)|(?:[-+*]|[0-9]{1,9}[.)]) )", content)):
                        break
                    paragraph.append(body[j])
            masked = comment_visible_lines([*paragraph, "", "x"], mask_literals_to_eof=True)
            in_comment = not masked[-1].strip()
            paragraph = _mask_multiline_examples(masked[:-2])
            visible[-1] = paragraph[0][len(prefix):]
            visible.extend(paragraph[1:])
        else:
            visible[-1] = original
    return visible


def _custom_role(data: bytes, notices: list[str] | None = None) -> bytes:
    """Only a contiguous block of top-level fields can establish ownership."""
    refusal = _blocked(_ROLE, "unrecognized or ambiguous role")
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise refusal from exc
    if b"\0" in data or b"\r" in data.replace(b"\r\n", b"\n"):
        raise refusal
    lines = data.splitlines(keepends=True)
    if not lines or not re.fullmatch(rb" {0,3}#[ \t]+Guru[ \t]*", lines[0].rstrip(b"\r\n")):
        raise refusal
    lines[0] = lines[0].replace(b"Guru", b"Investigator")
    fields = set()
    for index in range(1, len(lines)):
        line = lines[index].rstrip(b" \t\r\n")
        if not line:
            continue
        match = _FIELD.fullmatch(line)
        if not match or match[1] not in _FIELDS or match[1] in fields:
            raise refusal
        name, value = match.groups()
        if not re.fullmatch(_FIELDS[name], value) or b"<!--" in value:
            raise refusal
        if name == b"Last verified":
            try:
                date.fromisoformat(value.decode("ascii"))
            except ValueError as exc:
                raise refusal from exc
        # The role linter reads column-zero metadata before any examples.
        # Preserve accepted spacing and normalize only noncanonical prefixes.
        if not re.match(name + rb":[ \t]+", line):
            lines[index] = name + b": " + lines[index][match.start(2):]
        if name == b"Role":
            lines[index] = lines[index].replace(b"guru", b"investigator")
        if name == b"Shortcut":
            lines[index] = lines[index].replace(b"`Guru`", b"`Investigate`")
        fields.add(name)
        if len(fields) == len(_FIELDS):
            break
    else:
        raise refusal

    section = b""
    headings = set()
    seen = set()
    unresolved = []
    body_start = index + 1
    body = [item.rstrip(b"\r\n").decode("utf-8") for item in lines[body_start:]]
    visible = _visible_role_lines(body)
    for index, text in enumerate(visible, body_start):
        line = text.encode("utf-8")
        original = body[index - body_start]
        if not line or line.lstrip().startswith(b">"):
            continue
        if re.match(rb" {0,3}#[ \t]", line) or _FIELD.match(line):
            raise refusal
        if text != original:
            if _REFERENCE.search(line):
                unresolved.append(index + 1)
            continue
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
                continue
        if _REFERENCE.search(line):
            unresolved.append(index + 1)
    if notices is not None:
        notices.append(f"Preserve project edits from {_ROLE} in {_TARGET}.")
        if unresolved:
            notices.append("Review possible live references at " +
                           ", ".join(f"{_TARGET}:{line}" for line in unresolved))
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


def _check_inherited_acl(descriptor: bytes) -> None:
    """Refuse explicit Windows rules a new sibling would not inherit.

    SECURITY_DESCRIPTOR_RELATIVE uses offsets independent of pointer width.
    """
    import struct
    if len(descriptor) < 20 or descriptor[0] != 1:
        raise OSError("invalid security descriptor")
    control, owner, group, dacl = struct.unpack_from("<HII4xI", descriptor, 2)
    if not control & 0x8000 or any(pos % 4 for pos in (owner, group, dacl)):
        raise OSError("invalid relative security descriptor")
    if control & 0x1000 or not control & 4 or dacl < 20 or dacl + 8 > len(descriptor):
        raise OSError("protected or missing DACL")
    size, count = struct.unpack_from("<HH", descriptor, dacl + 2)
    if not count or size < 8 or size % 4 or dacl + size > len(descriptor):
        raise OSError("empty or invalid DACL")

    def sid_end(start, limit):
        if start < 20 or start + 8 > limit or descriptor[start] != 1:
            raise OSError("missing or invalid SID")
        parts = descriptor[start + 1]
        end = start + 8 + 4 * parts
        if parts > 15 or end > limit:
            raise OSError("invalid SID length")
        return end

    # Native validation permits absent components. Both are required for a move.
    for start in (owner, group):
        end = sid_end(start, len(descriptor))
        if start < dacl + size and end > dacl:
            raise OSError("SID overlaps DACL")
        if start < max(owner, group) < end:
            raise OSError("overlapping owner and group")
    offset = dacl + 8
    for _ in range(count):
        if offset + 4 > dacl + size:
            raise OSError("truncated access rule")
        flags, length = struct.unpack_from("<BH", descriptor, offset + 1)
        if not (flags & 0x10) or length < 16 or length % 4 or offset + length > dacl + size:
            raise OSError("explicit or invalid access rule")
        if descriptor[offset] in (0, 1):  # Ordinary allow/deny ACE: header, mask, SID
            sid_end(offset + 8, offset + length)
        offset += length


def _acl(path: Path) -> bytes:
    """Decline POSIX ACLs we cannot reproduce. On Windows compare the
    self-relative owner, group and DACL together (stat omits these)."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        # GetFileSecurityW can omit INHERITED_ACE on ordinary NTFS files.
        api = ctypes.WinDLL("advapi32")
        query = api.GetNamedSecurityInfoW
        ptr = wintypes.LPVOID
        query.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD) + (ctypes.POINTER(ptr),) * 5
        query.restype = wintypes.DWORD
        valid = api.IsValidSecurityDescriptor
        valid.argtypes, valid.restype = (ptr,), wintypes.BOOL
        length = api.GetSecurityDescriptorLength
        length.argtypes, length.restype = (ptr,), wintypes.DWORD
        free = ctypes.WinDLL("kernel32").LocalFree
        free.argtypes, free.restype = (ptr,), ptr
        descriptor = ptr()
        flags = 1 | 2 | 4  # OWNER | GROUP | DACL_SECURITY_INFORMATION
        status = query(str(path), 1, flags, None, None, None, None, ctypes.byref(descriptor))
        if status:
            raise ctypes.WinError(status)
        if not descriptor:
            raise OSError("missing security descriptor")
        try:
            if not valid(descriptor):
                raise OSError("invalid security descriptor")
            data = ctypes.string_at(descriptor, length(descriptor))
        finally:
            if free(descriptor):
                raise OSError("could not release security descriptor")
        _check_inherited_acl(data)
        return data
    if sys.platform == "darwin":
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        libc.acl_get_link_np.restype = ctypes.c_void_p
        acl = libc.acl_get_link_np(os.fsencode(path), 0x100)  # ACL_TYPE_EXTENDED
        if acl:
            libc.acl_free(ctypes.c_void_p(acl))
        elif ctypes.get_errno() == errno.ENOENT:  # Darwin reports no ACL as ENOENT.
            path.lstat()
            return b""
    elif sys.platform.startswith("linux"):
        attrs = os.listxattr(path, follow_symlinks=False)
        if not any("acl" in key.lower() for key in attrs):
            return b""
    raise OSError("cannot preserve file ACL")


def _protection(root, rel, info):
    path = root / rel
    try:
        acl = _acl(path)
        if os.name == "posix":
            # A subsequent carrier render replaces the file in this folder.
            # Its inherited ACL and ownership must also be predictable.
            _acl(path.parent)
            parent = path.parent.stat()
            group = (parent.st_gid if sys.platform == "darwin" or parent.st_mode & stat.S_ISGID
                     else os.getegid())
            if (info.st_uid, info.st_gid) != (os.geteuid(), group):
                raise OSError("different owner or group")
        if sys.platform == "win32":
            # The original stat came from an open handle. Windows path and
            # handle ctimes can disagree after a permission change.
            reread = _read(root, rel)
            if reread is None:
                raise OSError("file disappeared")
            current = reread[1]
            if (current.st_size, current.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
                raise OSError("file changed")
        else:
            current = path.lstat()
        if (current.st_dev, current.st_ino, current.st_ctime_ns) != (
                info.st_dev, info.st_ino, info.st_ctime_ns):
            raise OSError("file changed")
    except (OSError, AttributeError) as exc:
        raise _blocked(rel, "cannot verify ownership or ACLs for the move") from exc
    return info.st_uid, info.st_gid, acl


def _verify_target(root, target, replacement, identity, owner, mode):
    if target is None or target[0] != replacement:
        raise _blocked(_TARGET, "conflicting role")
    info = target[1]
    if ((info.st_dev, info.st_ino) != identity or info.st_nlink != 1 or
            stat.S_IMODE(info.st_mode) & ~mode or _protection(root, _TARGET, info) != owner):
        raise _blocked(_TARGET, "changed identity, ownership or broader permissions")


def migrate_investigator(root: Path, *, dry_run: bool = False,
                         notices: list[str] | None = None) -> list[str]:
    """Preflight the entire rename, leaving native replacements to the renderer."""
    from render_agent_surfaces import _repository_prompt_scope

    # A standalone upgrade preview needs the same registered names as apply.
    @_repository_prompt_scope
    def shortcuts_for(repo_root):
        return _active_shortcuts()

    legacy = legacy_codex_bytes(root)
    shortcuts = ()
    replacement = None
    sources = {}
    folders = {}
    for rel in (*_NATIVE, _ROLE):
        source = _read(root, rel)
        if source is None:
            continue
        if rel in _NATIVE and not shortcuts:
            shortcuts = shortcuts_for(root)
        shipped = _digest(rel, source[0], shortcuts) in _SHIPPED[rel]
        if rel == _ROLE:
            replacement = _rewrite(source[0]) if shipped else _custom_role(source[0], notices)
            owner = _protection(root, rel, source[1])
            mode = stat.S_IMODE(source[1].st_mode)
        elif not shipped:
            raise _blocked(rel, "custom or unrecognized file")
        if rel.endswith("/SKILL.md"):
            try:
                folder = (root / rel).parent.lstat()
            except OSError as exc:
                raise _blocked(rel, "cannot verify skill folder") from exc
            folders[rel] = (folder.st_dev, folder.st_ino)
        sources[rel] = source
    if legacy is not None and notices is not None:
        notices.append(f"Retire {LEGACY_CODEX} during skill rendering.")
    if not sources:
        return []

    for target in _NATIVE.values():
        if _read(root, target) is not None:
            raise _blocked(target, "destination already exists")
    existing = _read(root, _TARGET)
    if existing is not None:
        if replacement is None:
            raise _blocked(_TARGET, "conflicting role")
        identity = (existing[1].st_dev, existing[1].st_ino)
        _verify_target(root, existing, replacement, identity, owner, mode)

    if dry_run:
        return list(sources)

    # Import lazily because the full renderer calls this migration. Reuse its
    # exclusive publication and byte/identity checks at the removal boundary.
    from render_agent_surfaces import _remove_judged_entry, _write_move_target

    written = []
    # The role is last. An interruption leaves either the old role or its
    # exact translated copy alongside it, until the last unlink succeeds.
    for rel, (data, info) in sources.items():
        if rel == _ROLE:
            if _protection(root, rel, info) != owner:
                raise _blocked(rel, "source protection changed")
            if existing is None:
                _, identity = _write_move_target(root / _TARGET, replacement, root=root, mode=mode)
                written.append(_TARGET)
            _verify_target(root, _read(root, _TARGET), replacement, identity, owner, mode)
            if _protection(root, rel, info) != owner:
                raise _blocked(rel, "source protection changed during publication")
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
