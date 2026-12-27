#!/usr/bin/env python3
"""export_control — the A/E study's registry assembler (thin shim).

The study owns its assembler: it lives in `py_ae/export_control.py` beside the study
code it reads. This file keeps the documented pipeline path (`scripts/export_control.py`)
stable for the hooks, the gates and muscle memory. Engine law unchanged: nothing publishes
that the cards did not declare and the run did not measure.

    .venv/bin/python scripts/export_control.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from py_ae.export_control import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
