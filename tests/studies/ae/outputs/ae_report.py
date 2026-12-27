"""the A/E report — what the experience investigation prints"""
CARD = {
    'id': 'ae_report',
    'name': 'A/E report',
    'plain': 'actual over expected per book and cut, the headline A/E and the answer-key tie',
    'stage': 'outputs',
    'answer': 1,
    'view': 'pivot',
    'tone': 'plain',
}

USES = ['ae_result']


def measure(ctx):
    return {
        "name": "A/E report",
        "does": "prints actual over expected per book, with the workbook answer-key tie",
        "view": "pivot",
    }
