"""Preview offline arc pages. Use --check for drift or --write to publish."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import re
from urllib.parse import quote, unquote

import change_doc_checklist
import contained_files
import record_paths
import vocabulary_profile as vocab
from arc_markdown import ArcView, Delivery, Member, Record, parse
from repo_root import discover_root
from wave_lint_lib.constants import CONTAINER_STATUSES

_MARK = re.compile(rb'<!-- wavefoundry:arc-html v1 ([0-9a-f]{64}) -->\n')
_ERRORS = (OSError, ValueError, record_paths.RecordLayoutInvalid)


@dataclass(frozen=True)
class Snapshot:
    data: bytes
    identity: tuple[int, int] | None

    @classmethod
    def read(cls, root: Path, path: Path) -> Snapshot:
        data, info = contained_files.read_contained(root, path, max_bytes=8 << 20, follow_links=False)
        if info.st_nlink != 1:
            raise ValueError('Refusing multiply linked file')
        return cls(data, (info.st_dev, info.st_ino))

    def publish(self, root: Path, path: Path, data: bytes) -> None:
        if len(data) > 8 << 20:
            raise ValueError('Walkthrough exceeds size limit')
        contained_files.write_contained_bytes(root, path, data, no_links=True, expected_identity=self.identity,
                                              expected_bytes=self.data if self.identity else None)


def _target(member: Member) -> str:
    return unquote(member.target.strip('<>'))


def _resolve(root: Path, source: Path, members: tuple[Member, ...]) -> tuple[Delivery, ...]:
    if not members:
        return ()
    # Match only canonical relative URLs to files discovered by the configured
    # layout. Never open a path assembled from user-controlled Markdown.
    directories = record_paths.discover_wave_dirs(root)
    duplicates = record_paths.ambiguous_wave_ids(directories)
    paths = {Path(os.path.relpath(d / vocab.RECORD_FILENAME, source.parent)).as_posix(): d
             for d in directories}
    rows = []
    seen = set()
    for member in members:
        target = _target(member)
        folder = paths.get(target)
        status, href = 'unknown', ''
        warning = 'Missing, invalid or unrecognized record'
        if folder:
            key = record_paths.wave_id_of(folder)
            if key in duplicates:
                warning = 'Ambiguous record ID'
            elif key in seen:
                continue
            else:
                seen.add(key)
                try:
                    raw = Snapshot.read(root, folder / vocab.RECORD_FILENAME).data.decode('utf-8-sig')
                except (OSError, ValueError):
                    raw = ''
                match = change_doc_checklist.wave_status_match(raw, allow_backticks=True)
                ids = re.findall(rf'^{vocab.ID_KEY_RE}:[ \t]*(.+)$', raw.split('\n## ')[0], re.M)
                if ids and (len(ids) != 1 or ids[0].strip().strip('`').split(' ')[0] != key):
                    warning = 'Conflicting record identity'
                elif match and match[1].lower() in CONTAINER_STATUSES:
                    status = match[1].lower()
                    href = quote(target)
                    warning = ''
                    if member.summary and member.summary.casefold() != status:
                        warning = 'Record differs from summary: ' + member.summary
        rows.append(Delivery(member.label, status, member.summary, member.evidence, href, warning))
    return tuple(rows)


def _page(root: Path, path: Path, source: bytes, record: Record) -> bytes:
    from arc_page import render

    rows = _resolve(root, path, record.members)
    digest = sha256(source + b'\0' + repr(rows).encode()).hexdigest()
    view = ArcView(record.title, record.status, record.date, digest, quote(path.name),
                   vocab.ARC_NAME, vocab.CONTAINER_NAME_PLURAL, record.sections, rows, record.steps)
    body = render(view).encode()
    return f'<!-- wavefoundry:arc-html v1 {sha256(body).hexdigest()} -->\n'.encode() + body


def _backlink(data: bytes, href: str, previous: str) -> bytes:
    text = data.decode('utf-8-sig')
    header, _, _ = text.partition('\n## ')
    if re.search(r'^\[[^\]\n]+\]\(' + re.escape(href) + r'\)\s*$', header, re.M):
        return data
    # Replace only a generated header link, never a citation in the body.
    old = f'[Open the offline walkthrough]({previous})'
    link = f'[Open the offline walkthrough]({href})'
    if old in header.splitlines():
        return re.sub(rb'^' + re.escape(old.encode()) + rb'(?=\r?$)', link.encode(), data, count=1, flags=re.M)
    newline = b'\r\n' if b'\r\n' in data else b'\n'
    start, sep, rest = data.partition(newline + b'## ')
    encoded = link.encode()
    return start.rstrip(b'\r\n') + newline * 2 + encoded + newline + sep + rest


def _process(root: Path, path: Path, mode: str, wave: str) -> str:
    source = Snapshot.read(root, path)
    record = parse(source.data.decode('utf-8-sig'))
    if wave and not any(Path(target).parent.name.split(' ')[0] == wave for target in
                        [_target(m) for m in record.members] + ([] if record.mapped else [unquote(c) for c in record.candidates])):
        return ''
    # arc_record_path already validated the folder and configured kind.
    slug = path.parent.name.split(' ', 1)[1]
    output = path.with_name(f'{vocab.ARC_KIND}-{slug}.html')
    previous = path.with_suffix('.html')
    try:
        existing = Snapshot.read(root, output)
    except FileNotFoundError:
        existing = Snapshot(b'', None)
        try:
            legacy = Snapshot.read(root, previous)
        except FileNotFoundError:
            if wave:
                return ''
        else:
            # Lifecycle refresh never migrates filenames or creates new pages.
            if wave:
                output = previous
                existing = legacy
            else:
                mark = _MARK.match(legacy.data)
                if not mark or sha256(legacy.data[mark.end():]).hexdigest().encode() != mark[1]:
                    return 'custom or edited legacy page preserved'
    if existing.identity:
        mark = _MARK.match(existing.data)
        if not mark:
            return 'custom page preserved'
        if sha256(existing.data[mark.end():]).hexdigest().encode() != mark[1] and mode != 'rebuild':
            return 'edited page preserved (inspect before --rebuild)'
    if not record.mapped and record.candidates:
        return 'confirm delivery mapping in Markdown: ' + ', '.join(record.candidates)
    updated = _backlink(source.data, quote(output.name), quote(previous.name))
    if wave and updated != source.data:
        return 'missing backlink'
    page = _page(root, path, updated, record)
    if page == existing.data and updated == source.data:
        return 'current'
    if mode in ('preview', 'check'):
        return 'stale' if existing.identity else 'missing'
    if Snapshot.read(root, path) != source:
        raise ValueError('Source changed during generation')
    # Publish HTML first so a failed page write never leaves a broken link.
    changed = page != existing.data
    if changed:
        existing.publish(root, output, page)
    if updated != source.data:
        try:
            source.publish(root, path, updated)
        except _ERRORS:
            # Restore an existing page only while our revision is still present.
            # A new, unlinked page remains available for a safe retry.
            if changed and existing.identity:
                current = Snapshot.read(root, output)
                if current.data == page:
                    current.publish(root, output, existing.data)
            raise
    return 'written'


def run(root: Path, mode: str = 'preview', arc: str = '', wave: str = '') -> dict[str, str]:
    results = {}
    folders = sorted(record_paths.walk_arc_candidates(root))
    if arc and sum(folder.name.split(' ')[0] == arc for folder in folders) > 1:
        raise ValueError('Ambiguous record ID')
    for folder in folders:
        key, _, slug = folder.name.partition(' ')
        if arc and arc != key:
            continue
        try:
            path = record_paths.arc_record_path(root, f'{key}-{vocab.ARC_KIND} {slug}')
            result = _process(root, path, mode, wave)
        except _ERRORS as exc:
            result = f'cannot publish: {exc}'
        if result:
            results[folder.name] = result
    if arc and not results:
        raise ValueError('No matching record')
    return results


def refresh_wave(root: Path, wave_id: str) -> list[str]:
    """Post-commit advice only. The Markdown lifecycle has already succeeded."""
    try:
        results = run(Path(root), 'write', wave=wave_id.split(' ')[0])
        return [f'{name}: {state}. Inspect with wf arc-html --check --arc {name.split()[0]}'
                for name, state in results.items() if state not in ('current', 'written')]
    except Exception as exc:
        return [f'Walkthrough refresh failed: {exc}. Run wf arc-html --check.']


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root')
    parser.add_argument('--arc', help='Record ID prefix, for example 26916')
    modes = parser.add_mutually_exclusive_group()
    for mode in ('check', 'write', 'rebuild'):
        modes.add_argument('--' + mode, dest='mode', action='store_const', const=mode)
    args = parser.parse_args(argv)
    if args.mode == 'rebuild' and not args.arc:
        parser.error('--rebuild requires --arc')
    try:
        results = run(discover_root(args.root), args.mode or 'preview', args.arc or '')
    except _ERRORS as exc:
        parser.error(str(exc))
    for name, state in results.items():
        print(f'{name}: {state}')
    return int(bool(args.mode) and any(s not in ('written', 'current') for s in results.values()))
