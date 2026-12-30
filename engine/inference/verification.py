"""verification — internal audit checks prove every figure twice, inside this repo

This card also says where it sits in the reader's Output band — `answer` for the order,
`view`, `tone` and `plain_measured` for the face. The band is built from these bytes.
"""
CARD = {
    'id': 'verification',
    'name': 'verification',
    'plain': 'every figure proved twice inside this repo — counted once, cross-footed, repriced, deterministic',
    'answer': 1,
    'view': 'verification',
    'tone': 'green',
    'plain_measured': 'checks',
    'defs': ['a_e_ratio', 'expected_claims'],
    'stage': 'inference',
    'migrated': False,
    "calculates": False,
    "exempt_reason": 'a frame the reader checks figures in — every number on it was computed by the card named beside it',
}

USES = ['fp-audit']
