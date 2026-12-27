"""Small helpers for reading cached values out of the source workbooks.

Every figure/table is rebuilt from *cell values* (cached results are the ABS
inputs and the fitted baselines); no Excel formulas are recalculated.
"""
from __future__ import annotations
import datetime as _dt
import functools
import warnings

import openpyxl

from .config import ANALYSIS_WB, BASELINE_WB, SDRPREP_WB

warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")


@functools.lru_cache(maxsize=None)
def _load(path):
    return openpyxl.load_workbook(str(path), read_only=False, data_only=True)


def sheet(path, name):
    """Return the worksheet (cached) for a workbook path + sheet title."""
    return _load(path)[name]


def cell(ws, row, col):
    v = ws.cell(row=row, column=col).value
    return clean(v)


def clean(v):
    if isinstance(v, float):
        return v
    if isinstance(v, _dt.datetime):
        return v.date()
    if isinstance(v, str):
        v = v.strip()
        return v if v else None
    return v


def grid(ws, r1, c1, r2, c2):
    """2-D list of cleaned values, inclusive bounds (1-based)."""
    out = []
    for r in range(r1, r2 + 1):
        out.append([clean(ws.cell(row=r, column=c).value) for c in range(c1, c2 + 1)])
    return out


def find_row(ws, label, col=3, start=1, end=None, contains=False):
    """First row whose cell in `col` equals (or contains) `label`."""
    end = end or ws.max_row
    for r in range(start, end + 1):
        v = clean(ws.cell(row=r, column=col).value)
        if v is None:
            continue
        if (contains and str(label).lower() in str(v).lower()) or v == label:
            return r
    raise KeyError(f"row label {label!r} not found in col {col} of '{ws.title}'")


def find_cols(ws, label, row, c1=1, c2=None, contains=False):
    end = c2 or ws.max_column
    hits = []
    for c in range(c1, end + 1):
        v = clean(ws.cell(row=row, column=c).value)
        if v is None:
            continue
        if (contains and str(label).lower() in str(v).lower()) or v == label:
            hits.append(c)
    return hits


def row_values(ws, row, c1, c2):
    return [clean(ws.cell(row=row, column=c).value) for c in range(c1, c2 + 1)]


ANALYSIS = ANALYSIS_WB
BASELINE = BASELINE_WB
SDRPREP = SDRPREP_WB
