"""
knowledge_tab.py — the curation shelf, in this study's words.

The *decisions* about what is worth saying live in the reused layer: slide 05's
"Include in report" toggle, slide 06's per-recommendation equivalent, and the SQLite
table behind them, keyed to the content hash of the workbooks. What the reused layer
does not have is a place to look at the whole shelf at once — curated items arrive from
two different screens and are only ever seen one at a time.

This tab is that place, and it is deliberately thin: it reads and removes through
``pipeline.insights._knowledge`` and states nothing of its own, so there is no second
version of any number here to disagree with the screen.
"""

from __future__ import annotations

from typing import Any, Dict

import streamlit as st

from . import lexicon, source


def render(store: Dict[str, Any]) -> None:
    """Every curated item for this data snapshot, grouped by where it came from."""
    status = source.install()
    if not status.ready:
        from . import mount  # local import: the mount needs the layer too

        mount.unavailable(status)
        return
    from pipeline.insights import _knowledge

    data_sha, _ = _knowledge.data_identity(store)
    entries = _knowledge.entries(data_sha=data_sha)
    selection = _knowledge.selection(data_sha)

    st.subheader("Knowledge base")
    st.caption(
        "What a reviewer has decided belongs in the report. Items are pinned to this "
        f"data snapshot — `{data_sha[:12] or 'unknown'}` — so a finding curated against "
        "one version of the workbooks cannot be silently quoted from another."
    )
    counts = st.columns(3)
    counts[0].metric("Included", len(entries))
    counts[1].metric("From the screen", len(selection.stat) if selection else 0)
    counts[2].metric("From the model", len(selection.llm) if selection else 0)

    if not entries:
        st.info(
            "Nothing is curated yet. Open **Statistical Screen**, expand a finding and "
            "tick *Include in report*; do the same for a recommendation in **LLM "
            "Recommendations**. A report built with sections set to *From the knowledge "
            "base* then says exactly these things and nothing else."
        )
        return

    st.divider()
    for kind, label, note in (
        (_knowledge.STAT, "📊 Calculated findings",
         "Quoted verbatim from the statistical screen, with its test and its numbers."),
        (_knowledge.LLM, "🤖 Model recommendations",
         "Carried with the findings its citations resolved to at the time it was added."),
    ):
        rows = [e for e in entries if e.kind == kind]
        st.markdown(f"**{label}** · {len(rows)}")
        st.caption(note)
        if not rows:
            st.write("_None._")
            continue
        for entry in rows:
            with st.container(border=True):
                left, right = st.columns([6, 1])
                with left:
                    st.markdown(lexicon.substitute(entry.one_line()))
                    st.caption(
                        f"`{entry.ref}` · view **{entry.scope or '—'}** / "
                        f"{entry.factor or 'no cut'} · added {entry.created}"
                        + (f" · cites {lexicon.substitute(entry.matches)}"
                           if entry.matches else "")
                    )
                with right:
                    if st.button("Remove", key=f"kb_remove_{entry.id}"):
                        _knowledge.remove_by_id(entry.id)
                        st.rerun()
    st.divider()
    st.markdown(
        "**Reading the shelf.** The report builder's *Curated items* panel shows the same "
        "list while a report is being assembled, and the model is given these headlines "
        "as context before it is asked for new advice."
    )
