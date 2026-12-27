"""Central configuration: paths, cause vocabulary, colour scheme."""
from __future__ import annotations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "Source"
WORK = ROOT / "work"
OUTPUT = ROOT / "output"
FIGDIR = OUTPUT / "figures"
TABDIR = OUTPUT / "tables"

ANALYSIS_WB = SOURCE / "Analysis_Weekly_byCause_Dec25 v3.xlsm"
BASELINE_WB = SOURCE / "Baseline_2026_LM.xlsx"
SDRPREP_WB = SOURCE / "SDR_data_prep_2026_LM2.xlsx"

REPORT_YEAR = 2025

# Canonical cause keys used inside the workbook (as in sdrprep 'Weekly SDRs'
# headers and the '_factors' sheet).
CAUSE_KEYS = ["All Deaths", "Flu Only", "PNE Only", "Lower Resp", "Other Resp",
              "Cancer", "Heart", "Other Heart", "Vascular", "Diabetes",
              "Dementia", "Other", "COVID", "CoronerRef"]

# Display names as used in the 2025 report slides
CAUSE_DISPLAY = {
    "All Deaths": "All causes",
    "Flu Only": "Influenza",
    "PNE Only": "Pneumonia",
    "Lower Resp": "Lower respiratory",
    "Other Resp": "Other respiratory",
    "Cancer": "Cancer",
    "Heart": "Ischaemic heart disease",
    "Other Heart": "Other cardiac conditions",
    "Vascular": "Cerebrovascular disease",
    "Diabetes": "Diabetes",
    "Dementia": "Dementia",
    "Other": "Other unspecified diseases",
    "COVID": "COVID-19",
    "CoronerRef": "Coroner-referred deaths",
}

# Cause stacking order & colours for Figure 13 (annual SDR by cause)
FIG13_GROUPS = [
    ("Other", "#1F77B4"),
    ("Cancer", "#E2703A"),
    ("Cardio/cerebro vascular", "#A6A6A6"),   # Heart + Other Heart + Vascular
    ("Dementia", "#FFC000"),
    ("Diabetes", "#5B9BD5"),
    ("Respiratory (ex. COVID-19)", "#70AD47"),  # Flu+PNE+Lower+Other resp
    ("COVID-19", "#A9D18E"),
]
FIG13_MEMBERS = {
    "Other": ["Other"],
    "Cancer": ["Cancer"],
    "Cardio/cerebro vascular": ["Heart", "Other Heart", "Vascular"],
    "Dementia": ["Dementia"],
    "Diabetes": ["Diabetes"],
    "Respiratory (ex. COVID-19)": ["Flu Only", "PNE Only", "Lower Resp", "Other Resp"],
    "COVID-19": ["COVID"],
}

RESP_STACK = [
    ("Other Resp", "#2E4095", "Other Respiratory"),
    ("Lower Resp", "#4472A8", "Chronic lower respiratory conditions"),
    ("PNE Only", "#5B9B5B", "Pneumonia"),
    ("Flu Only", "#63C263", "Influenza"),
    ("COVID", "#3EE6F5", "COVID-19"),
]

# Slide palette (matches Figures in Insights_Mortality_2025.pdf)
C_BLUE = "#2E75B6"
C_LTBLUE = "#8FAADC"
C_ORANGE = "#ED7D31"
C_RED = "#FF0000"
C_BLACK = "#0D0D0D"
C_GREEN = "#548235"
C_DKBLUE = "#1F4E79"
C_BAND = "#C9D5EC"
C_GRID = "#D9D9D9"
C_GREY = "#808080"

MALE_BLUES = ["#C6DBEF", "#9ECAE1", "#6BAED6", "#3182BD", "#08519C"]
FEMALE_PINKS = ["#FDE0EB", "#F9B5CD", "#EC6B9A", "#C9256B", "#6E1037"]
