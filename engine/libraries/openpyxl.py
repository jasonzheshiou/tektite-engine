"""openpyxl — the kernel's xlsx loader shipped with the copied engine — imported by py_mortality.wbio, used by no py_ae step since the study tied to the dashboard’s published frames"""
CARD = {
    'id': 'openpyxl',
    'name': 'openpyxl',
    'stage': 'libraries',
    'library': 'openpyxl',
    'version': '3.1.5',
    'order': 7,
    'purpose': 'the kernel’s xlsx loader shipped with the copied engine — imported by py_mortality.wbio, used by no py_ae step since the study tied to the dashboard’s published frames',
    'used_by': ['inputs', 'calculations', 'outputs'],
}

USES = []


def measure(ctx):
    mod = __import__("openpyxl")
    installed = getattr(mod, "__version__", "unknown")
    return {
        "name": "openpyxl", "library": "openpyxl", "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{"k": "version", "v": installed}],
    }
