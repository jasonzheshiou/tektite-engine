"""which accounts the projection prints, and which of those rows are whole totals"""
CARD = {
    'id': 'accounts',
    'name': 'the account table',
    'plain': 'the rows a reader meets, and which of them stand for everything below them',
    'stage': 'outputs',
    'fact_columns': ["Revenue", "Licences", "Support", "Services"],
    'aggregate_labels': ["TOTAL - all revenue"],
    'aggregate_hints': ["total"],
    'column_renames': {"Licence": "Licences"},
}

USES = []
