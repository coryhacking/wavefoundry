#!/usr/bin/env python3
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import runpy
from pathlib import Path

BODY = Path(__file__).resolve().parents[2] / ".wavefoundry" / "framework" / "scripts" / "honest_account_hook.py"


if __name__ == "__main__":
    try:
        if BODY.is_file():
            sys.argv = [str(BODY), "claude", "stop"]
            runpy.run_path(str(BODY), run_name="__main__")
    except BaseException:
        pass
    raise SystemExit(0)
