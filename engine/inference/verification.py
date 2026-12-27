"""verification — 1,168 checks tie the dashboard's published A/E frames

This card also says where it sits in the reader's Output band — `answer` for the order,
`view`, `tone` and `plain_measured` for the face. The band is built from these bytes.
"""
CARD = {
    'id': 'verification',
    'name': 'verification',
    'plain': '1,168 checks tie the dashboard\u2019s published A/E frames',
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

USES = ['fp-tie']
