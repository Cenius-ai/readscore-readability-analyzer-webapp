"""Concrete long-sentence suggestions.

Every sentence above the chosen word threshold is listed longest-first with its
word count, its grade level and a specific place to cut it.  When nothing is
over the threshold the panel says so instead of showing an empty list.
"""

from __future__ import annotations

import html

from app import readability
from app.ui.formatting import plural


def render_suggestions(sentences: list[dict], threshold: int) -> str:
    flagged = readability.long_sentences(sentences, threshold)

    head = (
        '<div class="rs-section-head">'
        '<h3 class="rs-section-title">Long-sentence suggestions</h3>'
        f'<p class="rs-section-sub">{plural(len(flagged), "sentence")} longer than '
        f"{threshold} words</p>"
        "</div>"
    )

    if not flagged:
        body = (
            '<div class="rs-empty">'
            '<p class="rs-empty-title">No long sentences - nice and tight</p>'
            '<p class="rs-empty-body">Nothing in this document runs past '
            f"{threshold} words. Lower the threshold above to check the shorter "
            "sentences too.</p>"
            "</div>"
        )
        return f'<div class="rs-panel">{head}{body}</div>'

    items = []
    for rank, sentence in enumerate(flagged, start=1):
        grade = sentence.get("grade") or 0.0
        items.append(
            '<article class="rs-suggestion">'
            f'<p class="rs-suggestion-rank">#{rank} - {plural(sentence["words"], "word")} '
            f"- grade {grade:.1f}</p>"
            f'<p class="rs-suggestion-text">{html.escape(sentence.get("text", ""))}</p>'
            f'<p class="rs-suggestion-tip">{html.escape(sentence.get("tip", ""))}</p>'
            "</article>"
        )

    return (
        f'<div class="rs-panel">{head}'
        f'<div class="rs-suggestions">{"".join(items)}</div>'
        "</div>"
    )
