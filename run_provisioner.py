#!/usr/bin/env python3
"""Compatibility wrapper for the renamed provision-and-flash script."""

from __future__ import annotations

import runpy
from pathlib import Path


def main() -> int:
    target = Path(__file__).resolve().parent / "provision_and_flash.py"
    if not target.exists():
        print(f"Could not find {target}")
        return 1

    runpy.run_path(str(target), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
