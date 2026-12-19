"""Parse the public subset of Plan arc Markdown. Do not execute or transclude it."""
from __future__ import annotations

from dataclasses import dataclass
import re
from urllib.parse import unquote

import vocabulary_profile as vocab


@dataclass(frozen=True)
class Step:
    text: str


Line = str | Step | tuple[str, ...]


@dataclass(frozen=True)
class Section:
    title: str
    lines: tuple[Line, ...]


@dataclass(frozen=True)
class Member:
    label: str
    target: str
    summary: str
    evidence: str


@dataclass(frozen=True)
class Record:
    title: str
    status: str
    date: str
    sections: tuple[Section, ...]
    steps: tuple[str, ...]
    members: tuple[Member, ...]
    candidates: tuple[str, ...]
    mapped: bool


@dataclass(frozen=True)
class Delivery:
    label: str
    status: str
    summary: str
    evidence: str
    href: str
    warning: str


@dataclass(frozen=True)
class ArcView:
    title: str
    status: str
    date: str
    digest: str
    source_href: str
    arc_name: str
    wave_plural: str
    sections: tuple[Section, ...]
    waves: tuple[Delivery, ...]
    steps: tuple[str, ...]


_LINK = re.compile(r'(?<!!)\[([^\[\]\n]*)\]\(([^()\[\]\n]+)\)')
_HEADING = re.compile(r'^(#{1,6})[ \t]+(.+)$')
_LIST = re.compile(r'^(?:[-*+]|\d+[.)])\s+')
_PRIVATE = re.compile(r'\b(?:private|transcripts?|session handoff|agent notes)\b', re.I)


def _blocks(text: str):
    """Only public, top-level blocks can establish headings or table membership."""
    fence = ''
    rows = text.splitlines()
    index = 0
    while index < len(rows):
        raw = rows[index]
        index += 1
        if fence:
            if re.fullmatch(re.escape(fence[0]) + '{' + str(len(fence)) + ',}', raw.strip()):
                fence = ''
            continue
        commented = '<!--' in raw
        if commented:
            visible = []
            while '<!--' in raw:
                prefix, _, raw = raw.partition('<!--')
                visible.append(prefix)
                while '-->' not in raw:
                    if index == len(rows):
                        return
                    raw = rows[index]
                    index += 1
                raw = raw.partition('-->')[2]
            # Commented lines cannot admit public content, but a visible
            # privacy boundary must still suppress the following subtree.
            raw = ''.join(visible) + raw
            if not _PRIVATE.search(raw):
                continue
        if raw.startswith(('    ', '\t')):
            continue
        line = raw.strip()
        if match := re.match(r'^`{3,}|^~{3,}', line):
            fence = match.group()
            continue
        if match := _HEADING.match(line):
            yield len(match[1]), match[2].rstrip("#").rstrip()
        elif line.startswith('#') and _PRIVATE.search(line):
            # Invalid heading depth or spacing leaves no safe resume level.
            return
        elif (line and index < len(rows)
              and (match := re.fullmatch(r' {0,3}(=+|-+)[ \t]*', rows[index]))):
            index += 1
            yield 1 if match[1].startswith('=') else 2, line
        elif not commented:
            yield 0, line


def _cells(line: str) -> list[str]:
    cells = re.split(r'(?<!\\)\|', line)
    # Only the outer delimiters are optional. Preserve empty boundary cells.
    if cells and cells[0] == '':
        cells.pop(0)
    if cells and cells[-1] == '':
        cells.pop()
    return [cell.strip().replace(r'\|', '|') for cell in cells]


def _plain(line: str) -> str:
    return _LINK.sub(lambda m: m[1], line).replace('**', '').replace('`', '')


def parse(text: str) -> Record:
    """Only a dedicated delivery table admits records. Other links are preview hints."""
    title = status = date = heading = ''
    sections: list[Section] = []
    lines: list[Line] = []
    members: list[Member] = []
    candidates: list[str] = []
    steps: list[str] = []
    delivery = mapped = subsection = False
    unmapped = []
    hidden = 0
    table = 0
    for level, line in _blocks(text):
        if hidden:
            if not level or level > hidden:
                continue
            hidden = 0
        if level and _PRIVATE.search(line):
            hidden = level
            continue
        if level == 1 and not title and not heading:
            title = _plain(line)
            continue
        if level in (1, 2):
            if heading and lines and not delivery:
                sections.append(Section(heading, tuple(lines)))
            subsection = False
            heading, lines, table = _plain(line), [], 0
            delivery = heading.casefold() in ('delivery waves', 'delivery ' + vocab.CONTAINER_NAME_PLURAL.casefold())
            continue
        if not heading:
            key, _, value = line.partition(':')
            if key == 'Status':
                status = _plain(value.strip())
            if key == 'Last verified':
                date = _plain(value.strip())
            continue
        if delivery:
            if level:
                subsection = True
            if subsection:
                continue
            cells = _cells(line)
            if len(cells) < 3 or table != 2:
                unmapped.extend(m[2] for m in _LINK.finditer(line)
                                if unquote(m[2]).endswith('/' + vocab.RECORD_FILENAME))
            if len(cells) < 3:
                table = 0
            elif cells[0].casefold() in ('wave', vocab.CONTAINER_NAME.casefold()) and cells[1].casefold() == 'status':
                table = 1
            elif table == 1 and all(re.fullmatch(':?-{3,}:?', c) for c in cells):
                mapped, table = True, 2
            elif table == 2:
                match = _LINK.fullmatch(cells[0])
                members.append(Member(_plain(cells[0]), match[2] if match else '',
                                      _plain(cells[1]), _plain(cells[2])))
            else:
                table = 0
            continue
        for link in _LINK.finditer(line):
            if unquote(link[2]).endswith('/' + vocab.RECORD_FILENAME):
                candidates.append(link[2])
        if not line or line.startswith('>'):
            continue
        if heading.casefold() == 'workflow' and _LIST.match(line):
            step = _plain(_LIST.sub('', line))
            steps.append(step)
            lines.append(Step(step))
        elif line.startswith('|') and line.endswith('|'):
            lines.append(tuple(_plain(cell) for cell in _cells(line)))
        else:
            lines.append(_plain(_LIST.sub('', line)))
    if heading and lines and not delivery:
        sections.append(Section(heading, tuple(lines)))
    if not title:
        raise ValueError('Missing record title')
    return Record(title, status or 'unknown', date or 'unknown', tuple(sections),
                  tuple(steps), tuple(members), tuple(dict.fromkeys(unmapped or candidates)), mapped and not unmapped)
