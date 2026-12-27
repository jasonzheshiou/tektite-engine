"""networkx — the kernel's dependency-graph layout (enginegraph)"""
CARD = {
    'id': 'networkx',
    'name': 'networkx',
    'stage': 'libraries',
    'library': 'networkx',
    'version': '3.7',
    'order': 6,
    'purpose': "the kernel's dependency-graph layout (enginegraph)",
    'used_by': ['inputs', 'calculations', 'outputs'],
}

USES = []


def measure(ctx):
    mod = __import__("networkx")
    installed = getattr(mod, "__version__", "unknown")
    return {
        "name": "networkx", "library": "networkx", "version": CARD["version"],
        "installed": installed, "purpose": CARD["purpose"], "used_by": CARD["used_by"],
        "badge": "ok" if installed == CARD["version"] else "warn",
        "stats": [{"k": "version", "v": installed}],
    }
