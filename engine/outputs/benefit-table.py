"""A/E by benefit — the answer table the whole study exists to publish

Nothing here calculates: this card names the published answer grid the frame shows, produced
by the A/E-by-benefit card beside it.
"""
CARD = {
    'id': 'benefit-table',
    'name': 'A/E by benefit',
    'plain': 'exposure, actual, expected and A/E for Death, CI, TPD and IP — pooled over the window',
    'answer': 2,
    'view': 'findings',
    'frame': 2,
    'tone': 'green',
    'stage': 'outputs',
    'migrated': False,
    "calculates": False,
    "exempt_reason": 'the published table; its rows are the A/E-by-benefit card result, shown whole',
    'table_of': 'benefit_table',
}

USES = ['fp-benefit_table', 'fp-pooled']
