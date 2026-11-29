"""Sentence-by-sentence difficulty highlighting.

The submitted text is re-rendered one sentence per row, tinted into one of four
bands.  The grade and word count are both in the row and in its tooltip, and a
switch narrows the list to the sentences that actually cost the reader.
"""

from __future__ import annotations

import html

from app import readability
from app.ui.formatting import plural

BAND_COLOURS = {
    "easy": "var(--band-easy-rule)",
    "fairly-easy": "var(--band-fairly-easy-rule)",
    "difficult": "var(--band-difficult-rule)",
    "very-difficult": "var(--band-very-difficult-rule)",
}


def render_legend() -> str:
    items = []
    for band in readability.BANDS:
        colour = BAND_COLOURS[band.key]
        items.append(
            '<span class="rs-legend-item">'
            f'<span class="rs-swatch" style="background:{colour}"></span>'
            f"{html.escape(band.label)} - {html.escape(band.range_label)}"
            "</span>"
        )
    return f'<div class="rs-legend">{"".join(items)}</div>'


def _sentence_row(sentence: dict) -> str:
    band = sentence.get("band", "easy")
    grade = sentence.get("grade") or 0.0
    words = sentence.get("words", 0)
    tooltip = f"Grade {grade:.1f} - {plural(words, 'word')}"
    return (
        f'<p class="rs-sentence" data-band="{html.escape(band)}" '
        f'title="{html.escape(tooltip)}">'
        f"{html.escape(sentence.get('text', ''))} "
        f'<span class="rs-sentence-meta">G {grade:.1f} - {words}w</span>'
        "</p>"
    )


def render_highlight(sentences: list[dict], only_difficult: bool = False) -> str:
    total = len(sentences)
    difficult = [s for s in sentences if s.get("band") in readability.DIFFICULT_BANDS]
    visible = difficult if only_difficult else sentences

    summary = (
        f"{len(difficult)} of {plural(total, 'sentence')} are difficult or very difficult"
        if total
        else "No sentences scored yet"
    )
    if only_difficult:
        summary = f"Showing {len(visible)} of {plural(total, 'sentence')} - difficult and very difficult only"

    head = (
        '<div class="rs-section-head">'
        '<h3 class="rs-section-title">Sentence difficulty</h3>'
        f'<p class="rs-section-sub">{html.escape(summary)}</p>'
        "</div>"
    )

    if not visible:
        body = (
            '<div class="rs-empty">'
            '<p class="rs-empty-title">No difficult sentences</p>'
            '<p class="rs-empty-body">Every sentence in this document sits in the easy '
            "or fairly easy band. Switch off the difficult-only filter to see the full "
            "text again.</p>"
            "</div>"
        )
    else:
        rows = "".join(_sentence_row(sentence) for sentence in visible)
        body = f'<div class="rs-sentence-wrap">{rows}</div>'

    return f'<div class="rs-panel">{head}{render_legend()}{body}</div>'
