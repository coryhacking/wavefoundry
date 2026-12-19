"""Standalone offline arc walkthrough. Ownership belongs to the writer."""

from __future__ import annotations

from base64 import b64encode
from decimal import Decimal
from hashlib import sha256
from html import escape
import re
from itertools import groupby

from arc_markdown import ArcView, Section, Step



_DARK_PALETTE = "color-scheme:dark;--page:#101010;--ink:#F7F7F2;--panel:#102337;--muted:#B9C9D8;--line:#36526C;--link:#66D3ED;--soft:#233F59;--brand:#91CBE7;--ring:#C7B9FF;--green:#70DFC0;--warn:#FFBE60;--tip:#80F4DB;--base:#50AEFA"
_DARK_HERO = "background:radial-gradient(ellipse at 95% 82%,#102D38,transparent 60%),linear-gradient(120deg,#121313,#151819);box-shadow:inset 0 0 0 1px var(--line)"
_STYLE = """
:root{--page:#F7F7F2;--ink:#151515;--panel:white;--muted:#50616A;--line:#CDD9DC;--link:#006D91;--soft:#E9F1F3;--brand:#064766;--ring:#5744A1;--green:#006A59;--warn:#884900;--tip:#008383;--base:#064766}
:root[data-theme=light]{color-scheme:light}
:root[data-theme=dark]{DARK_PALETTE}
:root[data-theme=dark] .hero{DARK_HERO}
@media(prefers-color-scheme:dark){
 :root:not([data-theme]){DARK_PALETTE}
 :root:not([data-theme]) .hero{DARK_HERO}
}
.appearance{position:sticky;bottom:0;background:var(--page);padding:4px}
.appearance:not([hidden]){display:flex;gap:4px;margin:8px 0;grid-column:1/-1}
.appearance button{display:grid;place-items:center;background:transparent;border:0;border-radius:8px;color:var(--muted);width:36px;height:36px;padding:0;cursor:pointer}
.appearance button:hover,.appearance button[aria-pressed=true]{color:var(--link);background:var(--soft)}
.appearance svg{width:19px;height:19px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:var(--page);font:16px/1.55 system-ui,sans-serif;overflow-wrap:anywhere}
a,summary{color:var(--link);text-underline-offset:4px}
summary{font-weight:650;cursor:pointer}
:focus-visible{outline:3px solid var(--ring);outline-offset:3px}
section[tabindex="-1"]:focus,main:focus{outline:none}
.skip{position:absolute;top:-10rem;background:var(--panel);padding:.6rem;z-index:4}
.skip:focus{top:1rem}
.layout{max-width:1440px;margin:auto;padding:0 5vw;display:grid;grid-template-columns:200px minmax(0,1fr);gap:clamp(32px,3.5vw,52px)}
aside{position:sticky;top:0;align-self:start;padding:40px 0;max-height:100vh;overflow:auto}
.brand{display:flex;align-items:center;gap:.32em;font-weight:720;font-size:20px;letter-spacing:-.045em;text-decoration:none;color:inherit;width:fit-content}
.brand svg{width:1.4em;height:1.4em}
.brand stop:first-child{stop-color:var(--tip)}.brand stop:last-child{stop-color:var(--base)}
nav{margin-top:24px}
nav summary{display:none}
nav small{color:var(--muted);display:block;margin-bottom:12px}
nav a{display:block;padding:7px 14px;color:var(--muted);text-decoration:none;font-size:15px}
nav a:hover{text-decoration:underline;color:var(--link)}
nav a[aria-current]{background:var(--soft);color:var(--brand)}
nav a:focus-visible,.brand:focus-visible{outline-offset:-2px}
section{padding:40px 0;border-bottom:1px solid var(--line);scroll-margin-top:20px}
#_overview{border:none;padding-bottom:0}
small,caption{font:700 12px/1.6 ui-monospace,monospace;letter-spacing:.09em;text-transform:uppercase;color:var(--link)}
h1,h2{font:normal clamp(34px,3.6vw,52px)/1.05 Georgia,serif;letter-spacing:-.05em;margin:10px 0 20px}
p{max-width:72ch}
header{position:relative;isolation:isolate;overflow:hidden;border-radius:16px;background:radial-gradient(ellipse at 98% 78%,#096474,transparent 60%),linear-gradient(122deg,#071822,#092E46);color:white;padding:clamp(24px,4vw,56px);container-type:inline-size}
header svg{position:absolute;inset:0;width:100%;height:100%;z-index:-1;mask-image:linear-gradient(to right,transparent 35%,black)}
header small,em{color:#80F4DB}
h1{font-size:clamp(30px,7cqw,76px);max-width:18ch;margin-top:36px}
header p{max-width:38ch;color:#DFEFF2;font-size:18px}
header a{display:inline-block;color:#151515;background:#F7F7F2;padding:10px 15px;border-radius:8px;font-size:14px;font-weight:650;text-decoration:none;margin:12px 12px 0 0}
header a:hover{background:#80F4DB}
.metrics{display:flex;gap:8px;flex-wrap:wrap;margin-top:18px}
.metrics span,th{padding:8px 12px;color:var(--brand);background:var(--soft);border-radius:8px}
.metrics span{font-weight:600;font-size:14px}
.scroll{overflow:auto;margin:18px 0}
table{border-collapse:collapse;width:100%;font-size:15px}
caption{text-align:left;padding-bottom:10px}
th,td{text-align:left;padding:10px;vertical-align:top;border-bottom:1px solid var(--line);min-width:9em}
meter{display:block;width:100%}
li{padding:10px}li::marker{color:var(--link);font-weight:bold}
li>h3{font-size:1em;line-height:1.5;margin:0 0 .25em;color:var(--link)}
li>h3+p{margin:0}
article,.edge{padding:18px;margin:12px 0;border-radius:12px;background:var(--panel);border:1px solid var(--line)}
article h3{margin:0 0 12px}
article strong{border:1px solid;border-radius:24px;padding:2px 10px;color:var(--brand)}
.warning{color:var(--warn)}
/* Concept and evidence panels */
.storyboard,.research{margin:20px 0;display:grid;gap:12px}
.storyboard details,.research article{margin:0;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}
.storyboard summary{color:var(--link);font-weight:650;cursor:pointer}
.storyboard details[open]{border-color:var(--link)}
.storyboard summary small{margin-right:12px}
.storyboard .preview{background:var(--soft);padding:18px;border-radius:8px;margin:16px 0}
.storyboard .preview p{margin:6px 0;font-size:1.15em;font-weight:600}
.storyboard .question{color:var(--warn);margin-bottom:0}
.research article{border-left:4px solid var(--green)}
.research dl{margin-bottom:0}
.research dt{font-weight:650;color:var(--green)}
.research dd{margin:0 0 10px}
@media print{.storyboard details,.research article{break-inside:avoid}details::details-content{display:block}}
/* End concept and evidence panels */
.edge{display:grid;grid-template-columns:1fr 1fr 1fr;align-items:center;text-align:center;gap:10px}
.edge b{color:var(--brand)}.edge b:last-child{color:var(--green)}
.fork{border-left:4px solid var(--link)}.join{border-right:4px solid var(--green)}
.edge small{display:block;font-size:10px}
.edge span{font-size:14px;color:var(--muted)}.edge i{display:block;font:22px/1 system-ui;color:var(--link)}
footer{font:12px/1.6 monospace;color:var(--muted);padding:24px 0}
@media(max-width:64rem){
 .layout{display:block}
 aside{padding:12px 0;z-index:2;background:var(--page);max-height:65vh;border-bottom:1px solid var(--line)}
 nav{margin:0}nav small{display:none}nav summary{display:block;position:absolute;right:4px;top:12px}
 nav a:first-of-type{margin-top:10px}
 section,main{scroll-margin-top:72px}
 #_overview{padding-top:24px}
}
@media(max-width:36rem){.edge{grid-template-columns:1fr}.edge i{transform:rotate(90deg)}header svg{opacity:.36}.brand{font-size:17px}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}
@media print{
 aside,.skip,header svg,header a{display:none}
 .layout{display:block;padding:0}body,header,header small,header p,em{background:white;color:black}
 .scroll{overflow:visible}th,td{min-width:0}table{table-layout:fixed;font-size:10pt}
 article,tr,li,.edge{break-inside:avoid}h2,h3{break-after:avoid}
 details::details-content{display:block}
}
""".replace("DARK_PALETTE", _DARK_PALETTE).replace("DARK_HERO", _DARK_HERO)

_APPEARANCE = '''<div class="appearance" role="group" aria-label="Page theme" hidden><button type="button" data-mode="system" aria-label="System" title="System"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="4" width="20" height="13" rx="2"/><path d="M12 17v4M8 21h8"/></svg></button><button type="button" data-mode="light" aria-label="Light" title="Light"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg></button><button type="button" data-mode="dark" aria-label="Dark" title="Dark"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z"/></svg></button></div>'''

_SCRIPT = """
(() => {
  const panel = document.querySelector('aside .appearance');
  const system = matchMedia('(prefers-color-scheme: dark)');
  const key = 'wf-documents-theme';
  const valid = value => ['system', 'light', 'dark'].includes(value);
  let mode = 'system';
  function apply() {
    document.documentElement.dataset.theme = mode === 'system' ? (system.matches ? 'dark' : 'light') : mode;
    for (const button of panel.querySelectorAll('button')) {
      button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
    }
  }
  function choose(value) {
    mode = value;
    try {
      if (mode === 'system') localStorage.removeItem(key);
      else localStorage.setItem(key, mode);
    } catch {} // Offline file storage can be unavailable.
    apply();
  }
  const url = new URL(location.href);
  const incoming = url.searchParams.get('wf-theme');
  if (valid(incoming)) {
    choose(incoming);
    url.searchParams.delete('wf-theme');
    try { history.replaceState(history.state, '', url); } catch {}
  } else {
    try {
      const saved = localStorage.getItem(key);
      if (valid(saved)) mode = saved;
    } catch {}
    apply();
  }
  system.addEventListener('change', apply);
  addEventListener('storage', event => {
    if (event.key === key || event.key === null) {
      mode = valid(event.newValue) ? event.newValue : 'system';
      apply();
    }
  });
  const modifier = /Mac|iPhone|iPad/.test(navigator.platform) ? 'Meta' : 'Control';
  const hide = () => { panel.hidden = true; };
  addEventListener('keydown', event => { if (event.key === modifier) panel.hidden = false; });
  addEventListener('keyup', event => { if (event.key === modifier) hide(); });
  addEventListener('blur', hide);
  document.addEventListener('visibilitychange', hide);
  for (const button of panel.querySelectorAll('button')) {
    button.onclick = () => choose(button.dataset.mode);
  }
})();
const links = Array.from(document.querySelectorAll('nav a'));
const panels = links.map(link => document.getElementById(link.hash.slice(1)));
const menu = document.querySelector('nav details');
const narrow = matchMedia('(max-width:64rem)');
function resizeMenu() { menu.open = !narrow.matches; }
narrow.addEventListener('change', () => {
  const target = document.querySelector('section:target');
  const nearTop = target && links[panels.indexOf(target)]?.hasAttribute('aria-current');
  resizeMenu();
  if (nearTop) requestAnimationFrame(() => requestAnimationFrame(() => target.scrollIntoView()));
});
resizeMenu();
menu.addEventListener('click', event => {
  if (narrow.matches && event.target.closest('a')) menu.open = false;
});
menu.addEventListener('keydown', event => {
  if (event.key === 'Escape' && narrow.matches) {
    menu.open = false;
    menu.querySelector('summary').focus();
  }
});
function highlight() {
  const bottom = window.scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
  let current = panels.findLastIndex(panel => panel.getBoundingClientRect().top <= (narrow.matches ? 125 : 90));
  if (bottom && window.scrollY > 0) {
    const target = panels.findIndex(panel => panel.matches(':target') &&
      panel.getBoundingClientRect().top >= 0 && panel.getBoundingClientRect().top < innerHeight);
    current = target < 0 ? panels.length - 1 : target;
  }
  links.forEach((link, index) => {
    if (index === Math.max(current, 0)) {
      if (!link.hasAttribute('aria-current')) {
        link.setAttribute('aria-current', 'location');
        const nav = link.closest('aside');
        if (menu.open && nav.scrollHeight > nav.clientHeight)
          nav.scrollTop = link.offsetTop - nav.clientHeight / 2;
      }
    } else link.removeAttribute('aria-current');
  });
}
for (const event of ['scroll', 'hashchange', 'pageshow'])
  window.addEventListener(event, highlight);
highlight();
let collapsed = [];
window.addEventListener('beforeprint', () => {
  collapsed = Array.from(document.querySelectorAll('main details:not([open])'));
  collapsed.forEach(item => item.open = true);
});
window.addEventListener('afterprint', () => collapsed.forEach(item => item.open = false));
"""


def _hash(asset: str) -> str:
    return b64encode(sha256(asset.encode()).digest()).decode()


def _link(href: str, label: str) -> str:
    text = escape(label)
    if not href or href.startswith("/") or re.search(r"[:\\\s\x00-\x1f]", href):
        return text
    return f'<a href="{escape(href)}">{text}</a>'


def _delivery(view: ArcView) -> str:
    cards = []
    for wave in view.waves:
        warning = f'<p class="warning">{escape(wave.warning)}</p>' if wave.warning else ""
        evidence = f'<p><b>Evidence</b> {escape(wave.evidence)}</p>' if wave.evidence else ""
        cards.append(
            f'<article><h3>{_link(wave.href, wave.label)}</h3>'
            f'<strong>{escape(wave.status or "Unknown")}</strong>{warning}'
            f'{evidence}</article>'
        )
    return "".join(cards) or f"<p>No {escape(view.wave_plural)} linked yet.</p>"


def _step(text: str) -> str:
    label, _, detail = text.partition(" — ")
    if label and detail:
        return f"<li><h3>{escape(label)}</h3><p>{escape(detail)}</p></li>"
    return f"<li>{escape(text)}</li>"


def _meter(row: tuple[str, ...]) -> str:
    name, observed, scale = row
    if not name or not all(re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,12})?", v)
                           for v in (observed, scale)):
        return ""
    if not Decimal(scale) or Decimal(observed) > Decimal(scale):
        return ""
    return f'<meter aria-label="{escape(name)}" value="{observed}" max="{scale}"></meter>'


def _separator(row: tuple[str, ...]) -> bool:
    return all(re.fullmatch(r":?-{3,}:?", cell) for cell in row)


def _table(title: str, rows: list[tuple[str, ...]]) -> str:
    keys = tuple(cell.casefold() for cell in rows[0])
    if (len(rows) < 3 or not all(keys) or len(set(keys)) != len(keys)
            or any(len(row) != len(keys) for row in rows)
            or not _separator(rows[1])):
        return "".join(f"<p>{escape(' | '.join(row))}</p>" for row in rows)
    visual = ""
    if all(all(row) for row in rows[2:]):
        if keys == ("from", "interaction", "to"):
            visual = _connections(rows[2:])
        elif rows[0] == ("Screen", "User sees", "Action", "Open question"):
            visual = _storyboard(rows[2:])
        elif rows[0] == ("Evidence", "Source", "Limitation", "Next check"):
            visual = _research(rows[2:])
    headers = "".join(f'<th scope="col">{escape(cell)}</th>' for cell in rows[0])
    body = []
    for row in rows[2:]:
        bar = _meter(row) if keys == ("measure", "observed", "scale") else ""
        cells = "".join(f"<td>{escape(cell)}{bar if i == 1 else ''}</td>"
                        for i, cell in enumerate(row))
        body.append(f"<tr>{cells}</tr>")
    table = (f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(title)}">'
            f'<table><caption>{escape(title)}</caption><thead><tr>{headers}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')
    if visual:
        return visual + f'<details><summary>View as a table</summary>{table}</details>'
    return table


def _storyboard(rows: list[tuple[str, ...]]) -> str:
    screens = []
    for index, row in enumerate(rows, 1):
        screen, preview, action, question = map(escape, row)
        opened = " open" if index == 1 else ""
        screens.append(
            f'<details{opened}><summary><small>{index:02}</small>{screen}</summary>'
            f'<div class="preview"><small>Concept · Illustration only</small>'
            f'<p>{preview}</p></div><p><b>Proposed action</b> · {action}</p>'
            f'<p class="question"><b>Open question</b> · {question}</p></details>'
        )
    return '<div class="storyboard">' + ''.join(screens) + '</div>'


def _research(rows: list[tuple[str, ...]]) -> str:
    cards = []
    for row in rows:
        claim, source, limitation, check = map(escape, row)
        cards.append(
            f'<article><small>Reported evidence</small><h3>{claim}</h3>'
            f'<dl><dt>Source</dt><dd>{source}</dd><dt>Limitation</dt><dd>{limitation}</dd>'
            f'<dt>Next check</dt><dd>{check}</dd></dl></article>'
        )
    return '<div class="research">' + ''.join(cards) + '</div>'


def _connections(edges: list[tuple[str, ...]]) -> str:
    """Identify forks and joins by distinct neighbors, never by row position."""
    outgoing: dict[str, set[str]] = {}
    incoming: dict[str, set[str]] = {}
    for start, _, end in edges:
        outgoing.setdefault(start, set()).add(end)
        incoming.setdefault(end, set()).add(start)
    cards = []
    for start, action, end in edges:
        classes = ["edge"]
        left, right = escape(start), escape(end)
        if len(outgoing[start]) > 1:
            classes.append("fork")
            left += f"<small>{len(outgoing[start])} destinations</small>"
        if len(incoming[end]) > 1:
            classes.append("join")
            right += f"<small>{len(incoming[end])} sources</small>"
        cards.append(f'<div class="{" ".join(classes)}"><b>{left}</b><span>{escape(action)}'
                     f'<i aria-hidden="true">→</i></span><b>{right}</b></div>')
    return "".join(cards)


def _section(section: Section) -> str:
    parts = []
    for kind, lines in groupby(section.lines, type):
        if kind is Step:
            parts.append('<ol role="list">' + ''.join(_step(s.text) for s in lines) + '</ol>')
        elif kind is tuple:
            # Blank lines are absent from the public view. A fresh header
            # and separator must never become observations in a prior table.
            rows = list(lines)
            start = 0
            for i in range(2, len(rows)):
                if _separator(rows[i]) and i >= start + 3:
                    parts.append(_table(section.title, rows[start:i - 1]))
                    start = i - 1
            parts.append(_table(section.title, rows[start:]))
        else:
            parts.extend(f'<p>{escape(line)}</p>' for line in lines)
    return ''.join(parts)


_CREST = """<svg viewBox="0 0 100 100" aria-hidden="true">
<defs><linearGradient id="_crest" gradientUnits="userSpaceOnUse" x1="0" y1="14" x2="0" y2="86">
<stop/><stop offset="1"/></linearGradient></defs>
<path fill="url(#_crest)" d="M4.14 86h16l17.68 -52h-16ZM36.22 74h16l20.40 -60h-16ZM62.18 80h16l17.68 -52h-16Z"/></svg>"""


def _hero(view: ArcView, first: str, delivery: str) -> str:
    paths = ''.join(
        f'<path d="M{210+6*i} 510 C 730 460 {620+4*i} {-38+10*i} 1060 {55+7*i}"/>'
        for i in range(60)
    )
    words = view.title.split()
    split = max(1, len(words) // 2)
    title = escape(' '.join(words[:split]))
    if words[split:]:
        title += '<br><em>' + escape(' '.join(words[split:])) + '</em>'
    outcome = next((line for s in view.sections if s.title.casefold() == 'outcome'
                    for line in s.lines if isinstance(line, str)), '')
    lead = f'<p>{escape(outcome)}</p>' if outcome and len(outcome) <= 250 else ''
    closed = sum(w.status.casefold() == 'closed' for w in view.waves)
    unknown = sum(not w.status or w.status.casefold() == 'unknown' for w in view.waves)
    return f"""<section id="_overview"><header class="hero">
<svg viewBox="0 0 1000 480" preserveAspectRatio="none" aria-hidden="true"
 fill="none" stroke="url(#_swell)" opacity=".72">
<defs><linearGradient id="_swell" x1="0" y1="1" x2="1" y2="0">
<stop stop-color="#50AEFA"/><stop offset="1" stop-color="#80F4DB"/></linearGradient></defs>{paths}</svg>
<small>{escape(view.arc_name)} overview · {escape(view.status)}</small>
<h1>{title}</h1>{lead}
<a href="#{first}">Explore ↓</a><a href="#{delivery}">Delivery</a></header>
<div class="metrics"><span>Record verified · {escape(view.date)}</span>
<span>{escape(view.wave_plural)} · {len(view.waves)} linked</span>
<span>{closed} closed</span><span>{unknown} unknown</span></div></section>"""


def render(view: ArcView) -> str:
    """Render an offline snapshot. Only the resolver supplies delivery evidence."""
    contents = ['<a href="#_overview">Overview</a>']
    panels = []
    used = set()

    def add(title: str, body: str) -> str:
        base = re.sub("[^a-z0-9]+", "-", title.lower()).strip("-") or "section"
        anchor = base
        suffix = 1
        while anchor in used:
            suffix += 1
            anchor = f"{base}-{suffix}"
        used.add(anchor)
        contents.append(f'<a href="#{anchor}">{escape(title)}</a>')
        panels.append(f'<section id="{anchor}" tabindex="-1"><small>{len(contents)-1:02}</small>'
                      f'<h2>{escape(title)}</h2>{body}</section>')
        return anchor

    delivery_title = f"Delivery {view.wave_plural}"
    delivery = first = ""
    sections = list(view.sections)
    if view.steps and not any(s.title.casefold() == "workflow" for s in sections):
        position = next((i for i, s in enumerate(sections)
                         if s.title.casefold() in {"example", "path", "evidence limits", "next step"}),
                        len(sections))
        sections.insert(position, Section("Workflow", tuple(Step(step) for step in view.steps)))
    for section in sections:
        key = section.title.casefold()
        if key in {"evidence limits", "next step"} and not delivery:
            delivery = add(delivery_title, _delivery(view))
        label = {"example": "Illustration", "path": "Proposed path"}.get(key)
        prefix = f"<small>{label}</small>" if label else ""
        anchor = add(section.title, prefix + _section(section))
        first = first or anchor
    if not delivery:
        delivery = add(delivery_title, _delivery(view))

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'sha256-{_hash(_STYLE)}'; script-src 'sha256-{_hash(_SCRIPT)}'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(view.title)} · Wavefoundry</title>
<style>{_STYLE}</style>
</head>
<body id="_top">
<a class="skip" href="#_main">Skip to guide</a>
<div class="layout">
<aside><a class="brand" href="#_top">{_CREST}Wavefoundry</a>
<nav aria-label="Contents"><details open><summary>Contents</summary>
<small>{escape(view.arc_name)} overview</small>{''.join(contents)}</details></nav>{_APPEARANCE}</aside>
<main id="_main" tabindex="-1">
{_hero(view, first or delivery, delivery)}
{''.join(panels)}
<footer>Source digest <code>{escape(view.digest)}</code></footer>
</main>
</div>
<script>{_SCRIPT}</script>
</body>
</html>
"""
