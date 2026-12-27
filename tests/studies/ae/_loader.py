"""_loader.py — the A/E study's own data loading (underscore: not a card, skipped by the scanner).

A study-agnostic exporter calls load_data() to fill the context the input cards measure on. The
loading is the study's own decision; the kernel reader and the page never spell a data path.
"""
from __future__ import annotations

import sys
from pathlib import Path

FIXTURE = Path(__file__).resolve().parent
sys.path.insert(0, str(FIXTURE))
import run_swap  # noqa: E402  — the harness that already loads the A/E data read-only


def load_data() -> dict:
    pol, cl, qtab, key = run_swap.load()
    return {"exposure": pol, "claims": cl, "q_table": qtab, "answer_key": key}
