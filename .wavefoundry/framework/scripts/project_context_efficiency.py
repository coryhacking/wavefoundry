#!/usr/bin/env python3
"""Project pending context-efficiency generations without recording tool cost.

This entry point is intentionally fail-safe.  Turn-end hooks launch it detached;
the MCP monitor provides the same operation as a quiet-period safety net.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import sys  # noqa: E402

# Change 1zyv1: bytecode goes only to the project cache (``bytecode_cache``),
# never beside the sources; writes stay off until configure() enables the cache.
if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import bytecode_cache  # noqa: E402

if __name__ == "__main__":
    bytecode_cache.configure()



def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--root", default=".")
    args, _unknown = parser.parse_known_args(argv)
    try:
        import wf_server.context_efficiency_handlers as context_efficiency_handlers

        context_efficiency_handlers.project_pending_context_efficiency_root(
            Path(args.root).resolve(), automatic=True
        )
    except Exception:
        # A turn-end hook must never block or fail the host. Pending durable
        # generations remain available for the MCP quiet-period monitor or the
        # next lifecycle hard boundary.
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
