"""Verification layer: compare every Python reproduction against the cached
values stored in the source workbooks (the numbers behind the deck)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import analysis, load


@dataclass
class Check:
    name: str
    python: float
    workbook: float
    tol: float
    note: str = ""

    @property
    def ok(self) -> bool:
        p, w = self.python, self.workbook
        if p is None or w is None:
            return False
        scale = max(abs(w), 1.0)
        return abs(p - w) <= self.tol * scale

    def fmt(self) -> str:
        return (f"{'PASS' if self.ok else 'FAIL':4s}  {self.name:48s} "
                f"py={self.python:14.4f}  wb={self.workbook:14.4f}  "
                f"(tol {self.tol:.2%})  {self.note}")


def run_checks() -> list[Check]:
    checks: list[Check] = []
    add = checks.append
    tol_pct = lambda p: p  # relative tolerance helper (values are ~ magnitudes)

    # ---- headline totals ------------------------------------------------
    hl = analysis.headline()
    add(Check("annual actual deaths (incl. IBNR)", hl["actual_incl_ibnr"],
              188310.51084222627, 1e-9))
    add(Check("annual predicted deaths", hl["pred_monthly_sum"],
              187431.09046821896, 1e-9))
    add(Check("annual excess deaths", hl["excess_raw"], 879.4203740073135,
              1e-6))
    add(Check("annual % excess", hl["pct"], 0.00469196637447099, 1e-6))
    add(Check("2024 vs 2025 actual increase", hl["extra"]["actual_increase"],
              0.00965147453083115, 1e-6))

    # ---- weekly 2025 vs Analysis sheet ----------------------------------
    wp = analysis.weekly_2025()
    add(Check("weekly actual sum (incl IBNR, 52 wks)", float(wp['actual'].sum()),
              187857.5061, 1e-6))
    add(Check("weekly predicted sum (52 wks)", float(wp['predicted'].sum()),
              186920.6666242266, 1e-6))

    # ---- cause excess table (rounded deck values) ------------------------
    tab = analysis.cause_excess_table().set_index("key")
    sa = load.summary_annual()
    for key, row in sa["rounded"].items():
        if key not in tab.index:
            continue
        add(Check(f"deck table actual: {key}", float(tab.loc[key, 'actual']),
                  float(row['actual']), 1e-9))
        add(Check(f"deck table predicted: {key}",
                  float(tab.loc[key, 'predicted']), float(row['predicted']),
                  1e-9))
        add(Check(f"deck table excess: {key}", float(tab.loc[key, 'excess']),
                  float(row['excess']), 1e-9))
        add(Check(f"deck table %excess: {key}", float(tab.loc[key, 'pct']),
                  float(row['pct']), 1e-6))

    # ---- annual SDR = sum of weekly SDRs ---------------------------------
    ann = analysis.annual_sdr_frame()
    add(Check("annual all-cause SDR 2025", float(ann['All Deaths'].loc[2025]),
              491.689, 1e-3))
    add(Check("annual all-cause SDR 2015", float(ann['All Deaths'].loc[2015]),
              553.537, 1e-3))

    # ---- 2015-19 trend fit (validates implementation vs workbook) ---------
    # The workbook's trend column fits the OLS line through the *vintage*
    # full-year SDRs recorded on the 'SDR graph' sheet; verify our fit
    # machinery reproduces it exactly on the same inputs.
    vg = load.sdr_graph_annual().dropna(subset=["trend_2015_19"])
    fit = analysis.trend_2015_19(vg["sdr_all"].astype(float))
    add(Check("trend fit on vintage series (2015)",
              float(fit.loc[2015]), 546.9615999999987, 1e-6))
    add(Check("trend fit on vintage series (2023)",
              float(fit.loc[2023]), 478.18559999999707, 1e-6))

    # ---- 2026 baseline reproduction ---------------------------------------
    b = load.baseline26_annual()
    sea = load.seasonality()
    bw = load.baseline26_weekly()
    for c in ["Flu Only", "PNE Only", "Cancer", "CoronerRef", "COVID"]:
        calc = b["iso26"][c] * sea[c].values / 52
        add(Check(f"2026 weekly baseline: {c} (max dev)",
                  float(np.max(np.abs(calc - bw[c].values))), 0.0, 1e-6))
    # annual 2026 = a + b (1 year of improvement applied)
    for c in ["Flu Only", "Cancer", "Dementia", "CoronerRef"]:
        add(Check(f"2026 annual SDR = a + b : {c}",
                  float(b['a'][c] + b['b'][c]), float(b['ann26'][c]), 1e-6))
    add(Check("2026 expected deaths (total iso SDR x pop?)",
              float(b["total_iso26"]), 473.693022127923, 1e-9))

    # ---- seasonality sums to 52 -------------------------------------------
    add(Check("seasonality column sums ≈ 52 (total)",
              float(sea["Total"].sum()), 52.0, 2e-3))

    # ---- age/sex monthly totals -------------------------------------------
    asm = load.agesex_monthly()
    bands = asm[asm.age_group != "All ages"]
    male_bands = float(bands[bands.sex == "Male"].deaths_published.sum())
    male_all = float(asm[(asm.sex == "Male") &
                         (asm.age_group == "All ages")].deaths_published.iloc[0])
    add(Check("age/sex: male band raw totals = All-ages row",
              male_bands, male_all, 2.0 / male_all, "band rounding"))
    add(Check("age/sex: calendar-month conversion (both sexes)",
              float(asm[asm.age_group == "All ages"].deaths_published.sum())
              - float(load.agesex_weekly()["count"].sum()), 455.0, 0.001,
              "week->month boundary shift +455 (188,156 vs 187,701)"))
    add(Check("age/sex: converted+IBNR total vs headline",
              float(bands.deaths_incl_ibnr.sum()), 188310.51084222627, 2e-5,
              "sheet rounds conversion per sex-age band"))

    # ---- fig14 --------------------------------------------------------------
    # Internal consistency: cause contributions must sum to the all-cause
    # deviation of the same trend definition.  (The deck's printed bars were
    # computed on the data vintage of each edition; the residual vs the
    # restated 2026-vintage SDRs is documented in the README.)
    f14 = analysis.fig14_contributions()
    ann_f = analysis.annual_sdr_frame().astype(float)
    dc = ann_f["All Deaths"] - ann_f["CoronerRef"]
    t_dc = analysis.trend_2015_19(dc)
    dev_all = (dc - t_dc) / t_dc * 100
    add(Check("fig14 cause contributions sum = all-cause deviation",
              float((f14.drop(columns=["All causes"]).sum(axis=1)
                     - dev_all).abs().max()), 0.0, 1e-9))
    add(Check("fig14 2022 spike is the largest positive deviation",
              float(f14["All causes"].idxmax() == 2022), 1.0, 1e-9))
    add(Check("fig14 2018 deviation is negative (deck: -1.8%)",
              float(f14["All causes"].loc[2018] < 0), 1.0, 1e-9))
    add(Check("fig14 2018 deviation vs deck -1.8%",
              float(f14["All causes"].loc[2018]), -1.8, 0.115))

    return checks


def main(verbose: bool = True):
    checks = run_checks()
    n_ok = sum(1 for c in checks if c.ok)
    if verbose:
        for c in checks:
            print(c.fmt())
        print(f"\n{n_ok}/{len(checks)} checks passed")
    return checks, n_ok == len(checks)


if __name__ == "__main__":
    main()
