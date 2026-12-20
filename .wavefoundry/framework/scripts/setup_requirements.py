"""Canonical setup dependencies and CLI grammar; safe before tool-environment activation."""
from __future__ import annotations

import argparse
import contextlib
import contextvars
import os
from pathlib import Path

# Qualified shared semantic runtime; migration owns the retired Lance reader.
APSW_REQUIREMENT = "apsw==3.53.4.0"
SQLITE_VEC_REQUIREMENT = "sqlite-vec==0.1.9"
# Process information for tool-environment code (ADR 1z9df, wave 1zc7n);
# process_info reads the floor from PSUTIL_MIN_VERSION.
PSUTIL_MIN_VERSION = (6, 1)
PSUTIL_REQUIREMENT = "psutil>=6.1,<8"
REQUIRED_IMPORTS = {
    "fastembed": "fastembed",
    "httpx[socks]": "socksio",
    "igraph>=0.11": "igraph",
    "leidenalg>=0.10": "leidenalg",
    "numpy": "numpy",
    # mcp 2.x removed mcp.server.fastmcp; pin below 2 until the server migrates (wave 1z822).
    "mcp[cli]<2": "mcp",
    # Tree-sitter grammars for AST-accurate code chunking. chunker.py falls back to regex /
    # line-window chunkers when a grammar is absent.
    "tree-sitter>=0.24,<0.26": "tree_sitter",
    "tree-sitter-typescript": "tree_sitter_typescript",
    "tree-sitter-javascript": "tree_sitter_javascript",
    "tree-sitter-go": "tree_sitter_go",
    "tree-sitter-rust": "tree_sitter_rust",
    "tree-sitter-java": "tree_sitter_java",
    "tree-sitter-c": "tree_sitter_c",
    "tree-sitter-cpp": "tree_sitter_cpp",
    "tree-sitter-c-sharp": "tree_sitter_c_sharp",
    "tree-sitter-bash": "tree_sitter_bash",
    "tree-sitter-kotlin": "tree_sitter_kotlin",
    "tree-sitter-sql<0.3.12": "tree_sitter_sql",
    "tree-sitter-swift": "tree_sitter_swift",
    "tree-sitter-objc": "tree_sitter_objc",
    "tree-sitter-hcl": "tree_sitter_hcl",
    "tree-sitter-scss": "tree_sitter_scss",
    "tree-sitter-make": "tree_sitter_make",
    "tree-sitter-scala": "tree_sitter_scala",
    "tree-sitter-html": "tree_sitter_html",
    "tree-sitter-xml": "tree_sitter_xml",
    "tree-sitter-ruby": "tree_sitter_ruby",
    "tree-sitter-php": "tree_sitter_php",
    "tree-sitter-yaml": "tree_sitter_yaml",
    "tree-sitter-toml": "tree_sitter_toml",
    "tree-sitter-json": "tree_sitter_json",
    "tree-sitter-css": "tree_sitter_css",
    "tree-sitter-powershell": "tree_sitter_powershell",
    APSW_REQUIREMENT: "apsw",
    SQLITE_VEC_REQUIREMENT: "sqlite_vec",
    "networkx>=3.0": "networkx",
    PSUTIL_REQUIREMENT: "psutil",
}
# Wave 1zfd9: requirements the MCP server imports lazily and runs without, so a
# startup install of only these runs in the background after the server starts.
# A test pins that no module imported at server start imports them at module level.
STARTUP_DEFERRABLE_IMPORTS = frozenset({PSUTIL_REQUIREMENT})
CUDA_DEPENDENCY_IMPORTS = {
    "fastembed-gpu": "fastembed",
}
# Wave 1p517/1p52p: `onnx` pins model input dims to a static shape. GPU embedders need it for the
# FP16 acceleration path; the CPU INT8 reranker also needs it to build its static 40x512 graph.
GPU_ACCEL_IMPORTS = {
    "onnx": "onnx",
}



def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Set up the Wavefoundry semantic index", allow_abbrev=False)
    p.add_argument("--root", default=None, help="Repository root (default: current directory)")
    p.add_argument("--model-bundle", type=Path, help="Validate and materialize an offline model-set asset before setup")
    p.add_argument("--model-bundle-model-set-version", help="Expected independently versioned model set")
    p.add_argument("--full", action="store_true", help="Force full rebuild")
    p.add_argument("--prewarm-only", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--rechunk", action="store_true", help="Re-chunk every file but reuse embeddings by content hash (no version change; only new/changed chunks re-embed)")
    p.add_argument("--include-code", action="store_true", help="Build semantic code embeddings synchronously (default; kept for explicit CI/full-build callers)")
    p.add_argument("--background-code", action="store_true", help="Build docs index synchronously (unblocks MCP immediately), then spawn a detached background process for code embedding")
    p.add_argument("--background-docs", action="store_true", help="Build code index synchronously, then spawn a detached background process for docs embedding")
    p.add_argument("--docs-only", action="store_true", help="Build only docs/seed semantic embeddings in the foreground")
    p.add_argument("--code-only", action="store_true", help="Build only semantic code embeddings in the foreground")
    p.add_argument("--graph-only", action="store_true", help="Rebuild only the graph index without re-embedding semantic vectors")
    p.add_argument("--include-tests", action="store_true", help="Include target test files in semantic code indexing")
    p.add_argument("--include-generated", action="store_true", help="Include generated platform hook files in semantic code indexing")
    p.add_argument(
        "--deps-only",
        action="store_true",
        help="Provision the tool environment without warming models or publishing indexes.",
    )
    p.add_argument("--verbose", "-v", action="store_true")
    return p.parse_args(argv)


# The harness calls the index entry point with private flags and sometimes
# adjusted indexing options. A retry must replay the outer, user-owned request.
_request = contextvars.ContextVar("setup_request", default=None)


@contextlib.contextmanager
def setup_request(argv):
    if _request.get() is not None:
        yield
        return
    token = _request.set(tuple(argv))
    try:
        yield
    finally:
        _request.reset(token)


def retry_command(root, *, windows=None):
    """Render the selected checkout and options, independent of the next shell's cwd."""
    from setup_commands import format_command, powershell_quote, setup_command

    # Path.absolute keeps ".." after a symlink. Normalizing it lexically
    # can point the external retry at a different archive or model cache.
    options = []
    args = iter(_request.get() or ())
    for arg in args:
        name, equals, value = arg.partition("=")
        if name == "--root":
            if not equals:
                next(args, None)
        elif name == "--model-bundle":
            path = value if equals else next(args, None)
            if path is None:
                return "Check the missing --model-bundle argument before retrying setup."
            options.extend((name, str(Path(path).absolute())))
        else:
            options.append(arg)
    # A separate terminal may not inherit the agent's bundle selection.
    for flag, variable in (("--model-bundle", "WAVEFOUNDRY_MODEL_BUNDLE"),
                           ("--model-bundle-model-set-version", "WAVEFOUNDRY_MODEL_BUNDLE_MODEL_SET_VERSION")):
        value = os.environ.get(variable)
        if value and not any(arg.partition("=")[0] == flag for arg in options):
            options.extend((flag, str(Path(value).absolute()) if flag == "--model-bundle" else value))
    command = setup_command(root, *options, windows=windows)
    # Replay only the two cache locations, never the surrounding environment.
    # Do not persist changes in the operator's shell.
    locations = {}
    for key, leaf in (("FASTEMBED_CACHE_PATH", "fastembed"), ("WAVEFOUNDRY_ONNX_SRC_CACHE", "onnx-src")):
        value = os.environ.get(key)
        if value and value != str(Path.home() / ".wavefoundry" / "cache" / leaf):
            locations[key] = str(Path(value).absolute())
    if not locations or root is None:
        return command
    if windows is None:
        windows = os.name == "nt"
    if not windows:
        env = ["env", *(f"{key}={value}" for key, value in locations.items())]
        return format_command(env, windows=False) + " " + command
    save = "".join(f"${key}Before=$env:{key}; " for key in locations)
    apply = "".join(f"$env:{key}={powershell_quote(value)}; " for key, value in locations.items())
    restore = "".join(f"$env:{key}=${key}Before; " for key in locations)
    return f"& {{ {save}try {{ {apply}{command} }} finally {{ {restore}}} }}"
