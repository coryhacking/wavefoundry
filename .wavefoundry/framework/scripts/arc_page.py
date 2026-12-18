"""Standalone offline arc walkthrough. Ownership belongs to the writer."""

from __future__ import annotations

from base64 import b64encode
from hashlib import sha256
from html import escape
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from arc_markdown import ArcView


_STYLE = """
*{box-sizing:border-box}
body{margin:0;background:#F7F7F2;color:#151515;font:1.05rem/1.65 system-ui,sans-serif;overflow-wrap:anywhere}
a{color:#006D91;text-underline-offset:.2em}
:focus-visible{outline:3px solid #5744A1;outline-offset:3px}
.skip{position:absolute;left:1rem;top:-10rem;background:white;padding:.6rem}
.skip:focus{top:1rem}
header{background:#064766;color:#fff;padding:3rem max(6vw, (100vw - 72rem)/2)}
header a,header small{color:#9ce8d8}
small{font:bold .78rem/1.6 system-ui;letter-spacing:.1em;text-transform:uppercase}
h1,h2{font-family:Georgia,serif;font-weight:500;line-height:1.12}
h1{font-size:clamp(2.3rem,5vw,4.4rem);max-width:24ch;margin:.4em 0}
h2{font-size:2rem;margin:0 0 1rem}
h3{margin:0}
.layout{display:grid;grid-template-columns:14rem minmax(0,1fr);gap:6vw;width:min(88%,72rem);margin:2rem auto}
nav{align-self:start;position:sticky;top:1rem;max-height:95vh;overflow:auto;padding:.5rem;font-size:.93rem}
nav a{display:block;padding:.42rem .8rem;text-decoration:none;border-left:3px solid #cedad6}
nav a:hover,nav [aria-current]{background:#E9F1F3;border-color:#006D91;color:#064766}
section{padding:2rem 0;border-bottom:1px solid #c7d2cf;scroll-margin-top:1rem}
p{max-width:68ch}
ol{padding:0;display:grid;gap:1.45rem;counter-reset:step}
li,article{background:white;border:1px solid #c7d2cf;border-radius:.6rem;padding:1.2rem}
li{display:flex;align-items:center;gap:1rem;position:relative;counter-increment:step}
li:before{content:counter(step);background:#064766;color:white;text-align:center;border-radius:50%;flex:0 0 2rem;line-height:2rem}
li+li:after{content:"↓";position:absolute;top:-1.6rem;left:1.85rem;color:#064766}
article{margin:1rem 0}
strong{display:inline-block;background:#dbede8;color:#124941;padding:.1rem .6rem;border-radius:.3rem}
.warning{border-left:4px solid #ab531d;padding-left:1rem;color:#843a10}
footer{font-size:.85rem;color:#425965;padding:2rem 0}
summary{cursor:pointer;color:#064766;font-weight:650;padding:.45rem}
@media(min-width:48.01rem){summary{display:none}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}
@media(max-width:48rem){
.layout{display:block}
nav{top:0;z-index:2;background:#F7F7F2;border-bottom:1px solid #CDD9DC;max-height:60vh}
section,main{scroll-margin-top:4rem}
nav small{display:none}
}
@media print{
.layout{display:block;width:auto;margin:0}
nav,.skip{display:none}
header,header small,header a,li:before{background:white;color:black;padding:0}
article,li{break-inside:avoid}
h2,h3{break-after:avoid}
}
"""

_SCRIPT = """
const links = Array.from(document.querySelectorAll('nav a'));
const panels = links.map(link => document.getElementById(link.hash.slice(1)));
const menu = document.querySelector('nav details');
const narrow = matchMedia('(max-width:48rem)');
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
        const nav = link.closest('nav');
        if (menu.open && nav.scrollHeight > nav.clientHeight)
          nav.scrollTop = link.offsetTop - nav.clientHeight / 2;
      }
    } else link.removeAttribute('aria-current');
  });
}
for (const event of ['scroll', 'hashchange', 'pageshow'])
  window.addEventListener(event, highlight);
highlight();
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


def render(view: ArcView) -> str:
    """Render one immutable snapshot without consulting the filesystem."""
    contents = []
    panels = []
    used = set()

    def add(title: str, body: str) -> None:
        base = re.sub("[^a-z0-9]+", "-", title.lower()).strip("-") or "section"
        anchor = base
        suffix = 1
        while anchor in used:
            suffix += 1
            anchor = f"{base}-{suffix}"
        used.add(anchor)
        contents.append(f'<a href="#{anchor}">{escape(title)}</a>')
        panels.append(
            f'<section id="{anchor}" tabindex="-1"><h2>{escape(title)}</h2>{body}</section>'
        )

    workflow = "<ol role=\"list\">" + "".join(
        f"<li>{escape(step)}</li>" for step in view.steps
    ) + "</ol>"
    delivery_title = f"Delivery {view.wave_plural}"
    delivered = diagram = False
    explicit = any(s.title.casefold() == "workflow" for s in view.sections)
    for section in view.sections:
        key = section.title.casefold()
        if (not explicit and not diagram and view.steps
                and key in {"example", "path", "evidence limits", "next step"}):
            add("Workflow", workflow)
            diagram = True
        if key in {"evidence limits", "next step"} and not delivered:
            add(delivery_title, _delivery(view))
            delivered = True
        if key == "workflow" and view.steps and not diagram:
            add(section.title, workflow)
            diagram = True
        else:
            body = "".join(f"<p>{escape(line)}</p>" for line in section.lines)
            if key == "example":
                body = "<small>Illustration</small>" + body
            if key == "path":
                body = "<small>Proposed path</small>" + body
            add(section.title, body)
    if not diagram and view.steps:
        add("Workflow", workflow)
    if not delivered:
        add(delivery_title, _delivery(view))

    title = escape(view.title)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'sha256-{_hash(_STYLE)}'; script-src 'sha256-{_hash(_SCRIPT)}'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{_STYLE}</style>
</head>
<body>
<a class="skip" href="#_main">Skip to guide</a>
<header><small>Wavefoundry / {escape(view.arc_name)}</small>
<h1>{title}</h1>
<strong>{escape(view.status)}</strong> · {escape(view.date)} · {_link(view.source_href, "Read Markdown source")}
</header>
<div class="layout">
<nav aria-label="Contents"><details open><summary>Contents</summary><small>Contents</small>{''.join(contents)}</details></nav>
<main id="_main" tabindex="-1">
{''.join(panels)}
<footer>Source digest <code>{escape(view.digest)}</code></footer>
</main>
</div>
<script>{_SCRIPT}</script>
</body>
</html>
"""
