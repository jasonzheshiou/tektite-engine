"""the Lab — free exploration of every published dataset

The bench re-folds the exported cubes (pooled answers, by-year, the factor grids);
it never computes a new statistic (engine law 1).
"""
CARD = {
    'id': 'lab',
    'name': 'the Lab',
    'plain': 'free exploration of every dataset',
    'answer': 9,
    'view': 'lab',
    'tone': 'plain',
    'stage': 'pivots',
    'migrated': False,
    "calculates": False,
    "exempt_reason": "the reader's own lab: slices and re-folds of what this study already published",
}

USES = ["fp-pooled", "fp-by_year"]
