"""python — the standard library; the one place the runtime and stdlib are declared"""
CARD = {
    'id': 'python',
    'name': 'python (standard library)',
    'stage': 'libraries',
    'library': 'stdlib',
    'version': '3.12.15',
    'order': 0,
    'purpose': 'the runtime and its standard library — pathlib, json, math, hashlib, datetime, functools',
    'used_by': ['inputs', 'definitions', 'calculations', 'outputs'],
}

USES = []


def measure(ctx):
    import sys
    installed = sys.version.split()[0]
    return {
        "name": "python (standard library)", "library": "stdlib", "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{"k": "version", "v": installed}],
    }
