"""the study's story content, per frame — figures from the compute chain, words the study's own"""
CARD = {
    'id': 'story',
    'name': 'the study’s story content',
    'plain': 'the blocks each story frame renders, measured from what the engine computed',
    'stage': 'outputs',
    'story_blocks': True,
    'calculates': False,
    'exempt_reason': 'arranges the figures the calculation cards already produced; computes nothing new',
}

USES = ['ae_result']


def measure(ctx):
    v = ctx.get("values", {}).get("ae_result") or {}
    h = v.get("headlines") or {}
    pb = h.get("per_book") or {}
    books = [b for b in ["Death", "CI", "TPD", "IP"] if b in pb]
    rows = [{"book": b, "actual": pb[b]["actual"],
             "expected": round(pb[b]["expected"], 1), "A/E": round(pb[b]["ae"], 4)} for b in books]
    rows.append({"book": "Total", "actual": h.get("total_actual", 0),
                 "expected": round(h.get("total_expected", 0), 1), "A/E": round(h.get("ae", 0), 4)})
    tie = f"{v.get('n_checks', 0)}/{v.get('n_total', 0)}"
    return {
        "headline": [
            {"k": "h2", "text": "A/E experience investigation"},
            {"k": "metrics", "items": [
                {"label": "Actual claims", "value": f"{h.get('total_actual', 0):,}"},
                {"label": "Expected", "value": f"{h.get('total_expected', 0):,.1f}"},
                {"label": "A/E", "value": f"{h.get('ae', 0):.4f}"},
                {"label": "A − E", "value": f"{h.get('a_minus_e', 0):,.1f}"}]},
            {"k": "info", "text": f"Answer-key tie **{tie}**. A/E = Actual / Expected over 2015–2024; "
                                  "an A/E below 1 means fewer claims than the reinsurer basis expected."},
        ],
        "by_book": [
            {"k": "h2", "text": "A/E by book"},
            {"k": "table", "rows": rows,
             "caption": "Actual over expected per benefit, pooled across every rating cut"},
        ],
        "method": [
            {"k": "h2", "text": "How A/E is computed"},
            {"k": "md", "text":
             "**Person-years (PY)** — the overlap of each policy's cover with the calendar year, "
             "`max(0, min(expiry, lapse, 31-Dec) − max(issue, 1-Jan) + 1) / 365.25`, per cover flag.\n\n"
             "**Q_all(benefit)** — the book-weighted rate `SUM(PY·q) / SUM(PY)` over the exposure grid.\n\n"
             "**Expected(level)** = PY(level) × Q_all(benefit). **Actual** = claims with onset in "
             "2015–2024. **A/E** = Actual / Expected."},
        ],
    }
