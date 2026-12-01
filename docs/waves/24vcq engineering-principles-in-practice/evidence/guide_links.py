"""Verify navigable, file-relative Markdown links in the published entry instructions."""
from pathlib import Path
from urllib.parse import unquote, urlsplit

try:
    from markdown_it import MarkdownIt
except ImportError:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / ".wavefoundry/framework/scripts"))
    from venv_bootstrap import activate_tool_venv

    activate_tool_venv()
    from markdown_it import MarkdownIt


def links_to(carrier, text, expected):
    if not expected.is_file():
        return False
    parser = MarkdownIt("commonmark")
    for block in parser.parse(text):
        for token in block.children or ():
            if token.type != "link_open":
                continue
            href = urlsplit(token.attrGet("href"))
            path = Path(unquote(href.path))
            if href.scheme or href.netloc or href.query or href.fragment or path.is_absolute():
                continue
            candidate = carrier.parent / path
            if candidate.is_file() and candidate.samefile(expected):
                return True
    return False
