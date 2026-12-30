"""the report the reader gets — which page of the study's own answer each block belongs to

This card *is* the study's arrangement of its own output: the story's Output frame reads
these rows out of the bundle and keeps no list of its own. There is no external printed deck
to answer to — the study IS the publication — so each row names the study's own section.
"""
CARD = {
    'id': 'report',
    'name': 'the report the reader gets',
    'plain': "which section each block answers — the Output frame reads this card instead of keeping its own list",
    'stage': 'outputs',
    'src': 'engine/outputs/report.py',
    'migrated': False,
    "calculates": False,
    "exempt_reason": 'an arrangement the reader reads: it names which block answers which section and works out nothing',

    'questions': ["headline", "trend", "age", "factors", "verdict"],

    'blocks': [
        {"id": "headline", "name": "the answer", "kind": "the headline A/E"},
        {"id": "fig-ae-by-year", "name": "A/E by claim year", "kind": "line chart"},
        {"id": "fig-exposure-py", "name": "exposure behind the answer", "kind": "line chart"},
        {"id": "fig-claims-vs-expected", "name": "actual vs expected by benefit", "kind": "bar chart"},
        {"id": "fig-ae-by-ageband", "name": "A/E by attained age", "kind": "bar chart"},
        {"id": "fig-ae-by-gender", "name": "A/E by gender", "kind": "bar chart"},
        {"id": "fig-factor-heat", "name": "A/E across the risk factors", "kind": "heat map"},
        {"id": "benefit-table", "name": "A/E by benefit", "kind": "table"},
        {"id": "verdict", "name": "the verdict", "kind": "text"},
        {"id": "verification", "name": "the internal audit", "kind": "proof"},
    ],

    'deck': [
        {"page": "1", "deck": "the answer", "prints": "47,100 claims against 47,860.8 expected — A/E 0.984", "block": "headline", "drawn": "app"},
        {"page": "2", "deck": "the trend", "prints": "A/E by claim year, one line per benefit", "block": "fig-ae-by-year", "drawn": "python"},
        {"page": "2", "deck": "the exposure", "prints": "person-years behind every ratio", "block": "fig-exposure-py", "drawn": "python"},
        {"page": "3", "deck": "actual vs expected", "prints": "the headline identity drawn per benefit", "block": "fig-claims-vs-expected", "drawn": "python"},
        {"page": "4", "deck": "by age", "prints": "A/E by attained-age band", "block": "fig-ae-by-ageband", "drawn": "python"},
        {"page": "4", "deck": "by gender", "prints": "A/E by gender, by benefit", "block": "fig-ae-by-gender", "drawn": "python"},
        {"page": "5", "deck": "the factors", "prints": "A/E across occupation, smoker, state, channel, premium type and super", "block": "fig-factor-heat", "drawn": "python"},
        {"page": "6", "deck": "the audit", "prints": "every figure proved twice — counted once, cross-footed, repriced, deterministic", "block": "verification", "drawn": "app"},
    ],

    'notDrawn': [],
}

USES = []
