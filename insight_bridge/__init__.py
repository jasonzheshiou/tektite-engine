"""
insight_bridge — the Experience Investigation Dashboard's insight layer, run on
mortality data.

Nothing here re-implements statistics, prompting, chat or report writing. Those live
in the sibling project ``Experience_Investigation_Dashboard`` (EID), which keeps
changing. This package is the **seam**: it turns the mortality study's own numbers
into the frame contract EID's kernel already reads, mounts EID's slides into this
app's tabs, and re-labels the layer's insurance vocabulary as mortality vocabulary on
the way through.

Why a seam instead of a copy: every component being reused here (the twelve-detector
statistical screen, the LLM recommendations, Ask the Data, the Report Builder and the
report knowledge base) is edited in EID. Copying it into this repo would freeze an old
version of somebody else's live code. Importing it means an EID change reaches the
mortality study automatically — so the surface this package touches is deliberately
small, enumerated in :mod:`insight_bridge.source`, checked at startup, and reported in
the app when it drifts rather than crashing.

The one contract the kernel actually depends on is a dictionary of DataFrames:

    ae_summary, ae_by_year, ae_by_factor, ae_by_factor_year, ae_spine,
    credibility_scores, chi_squared_test, assumption_coverage

plus ``bundle_meta`` / ``bundle_dir`` / ``benefits_available`` for identity. Columns
are the dashboard's ``SHARED_COLUMNS`` — ``ClaimCount`` is deaths here, ``Benefit`` is
a cause group, and ``PersonYears`` is the standard-population equivalent implied by
deaths / SDR. :mod:`insight_bridge.frames` writes that translation once.

Modules:

    source.py   locate EID, import it, redirect its config, verify the API surface
    lexicon.py  insurance -> mortality vocabulary, applied at three chokepoints
    frames.py   mortality data -> the eight-frame contract
    mount.py    the sidebar scope controls and the four tabs
"""
