#!/usr/bin/env python3
"""Schedule the context-efficiency worker for the owning installation."""

from __future__ import annotations

import sys
from pathlib import Path

if __name__ == "__main__" or sys.pycache_prefix is None:
    sys.dont_write_bytecode = True


def main() -> int:
    scripts = Path(__file__).resolve().parent
    worker = scripts / "project_context_efficiency.py"
    if worker.is_file():
        from stop_coordinator import detach
        detach(worker, "--root", str(scripts.parents[2]))
    return 0


if __name__ == "__main__":
    try:
        import bytecode_cache
        bytecode_cache.configure()
    except ImportError:
        pass
    raise SystemExit(main())
