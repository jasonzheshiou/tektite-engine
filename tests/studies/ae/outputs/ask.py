"""what the Ask dock may say about this study, and the story's frame navigation"""
CARD = {
    'id': 'ask',
    'name': 'what the ask dock may say about this study',
    'plain': "the study's name for itself and what each story frame is for",
    'stage': 'outputs',
    'calculates': False,
    'exempt_reason': 'the study’s own frame guide and dock words; nothing is worked out here',
    'identity': 'an actuarial actual-over-expected experience investigation',
    'greeting': 'Ask about the A/E result — overall or by book.',
    'knows': ['the overall A/E', 'A/E by book', 'how A/E is computed'],
    'knows_chips': ['overall A/E', 'A/E by book', 'method'],
    'frames': [
        {'frame': 1, 'name': 'Headline', 'key': 'headline', 'icon': '📊',
         'describes': 'the overall actual-over-expected result and the answer-key tie'},
        {'frame': 2, 'name': 'By book', 'key': 'by_book', 'icon': '📚',
         'describes': 'A/E per benefit — Death, CI, TPD, IP'},
        {'frame': 3, 'name': 'Method', 'key': 'method', 'icon': '📐',
         'describes': 'how person-years, Q_all, Expected and Actual combine into A/E'},
        {'frame': 4, 'name': 'Sign off', 'key': 'signoff', 'icon': '✍️',
         'describes': 'approve the assumptions, the system verification and the definitions once; the engine enforces them on every use'},
    ],
}
