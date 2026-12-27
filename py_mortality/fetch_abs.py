"""Optional ABS auto-fetch scaffold (Context.txt 'Automation').

Pulls provisional mortality statistics from the ABS Data API
(https://data.abs.gov.au/api - free registration for an API key) and
compares the latest release against the weekly counts already stored in the
analysis workbook, so IBNR/revision movements can be seen versus the
workbook's expectations.

Usage:
    export ABS_API_KEY=...
    python -m py_mortality.fetch_abs
"""
from __future__ import annotations

import json
import os
import urllib.request

ABS_API = "https://api.abs.gov.au"
TABLE = "ABS_Mortality/1.0.0/deaths.weekly"  # weekly deaths by sex/age


def fetch_latest(url: str = TABLE, key: str | None = None) -> dict:
    key = key or os.environ.get("ABS_API_KEY")
    if not key:
        raise RuntimeError("Set ABS_API_KEY (free key from data.abs.gov.au) "
                           "to enable the auto-fetch step.")
    req = urllib.request.Request(f"{ABS_API}/{url}",
                                 headers={"X-API-KEY": key})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def compare_with_workbook(data: dict) -> None:
    """Placeholder comparison step: align the ABS release (data['Data']) on
    year/week/sex/age and diff against py_mortality.weekly_actual_counts()."""
    raise NotImplementedError(
        "Wire the fetched series against load.weekly_actual_counts() once "
        "the ABS key is provisioned; structure mirrors the '_factors' IBNR "
        "development comparison.")


if __name__ == "__main__":
    try:
        d = fetch_latest()
        compare_with_workbook(d)
    except (RuntimeError, NotImplementedError) as e:
        print(e)
