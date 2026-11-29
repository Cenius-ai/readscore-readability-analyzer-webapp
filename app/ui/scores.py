"""The four score cards and the supporting stat strip.

Cards are deliberately self-explanatory: a value, its unit and one line saying
who can read prose at that level.  A metric that cannot be computed for a very
short document says so instead of showing a misleading zero.
"""

from __future__ import annotations

import html

from app import readability
from app.readability import Band
from app.ui.formatting import humanise_timestamp, plural

FLESCH_UNIT = "/ 100"

#: Flesch Reading Ease mapped onto the same four bands used for sentences.
FLESCH_BAND_THRESHOLDS: tuple[tuple[float, str], ...] = (
    (70.0, "easy"),
    (60.0, "fairly-easy"),
    (40.0, "difficult"),
    (float("-inf"), "very-difficult"),
)


def band_for_flesch(value: float | None) -> str:
    if value is None:
        return "easy"
    for threshold, key in FLESCH_BAND_THRESHOLDS:
        if value >= threshold:
            return key
    return "very-difficult"


def band_for_grade(value: float | None) -> Band:
    if value is None:
        return readability.BANDS[0]
    return readability.band_for_grade(value)


def _card(label: str, value: str, unit: str, note: str, band: str, empty: bool) -> str:
    unit_html = f"<small>{html.escape(unit)}</small>" if unit else ""
    empty_attr = ' data-empty="true"' if empty else ""
    return (
        f'<article class="rs-card" data-band="{band}">'
        f'<p class="rs-card-label">{html.escape(label)}</p>'
        f'<p class="rs-card-value"{empty_attr}>{html.escape(value)}{unit_html}</p>'
        f'<p class="rs-card-note">{html.escape(note)}</p>'
        "</article>"
    )


def render_score_cards(analysis: dict) -> str:
    scores = analysis.get("scores", {})
    flesch = scores.get("flesch_reading_ease")
    flesch_label, flesch_note = readability.describe_flesch(flesch)

    cards = [
        _card(
            "Flesch Reading Ease",
            f"{flesch:.1f}" if flesch is not None else "Not enough text",
            FLESCH_UNIT if flesch is not None else "",
            f"{flesch_label} - {flesch_note}" if flesch is not None else flesch_note,
            band_for_flesch(flesch),
            flesch is None,
        )
    ]

    for key, label in (
        ("flesch_kincaid_grade", "Flesch-Kincaid Grade"),
        ("gunning_fog", "Gunning Fog"),
        ("smog", "SMOG Index"),
    ):
        value = scores.get(key)
        cards.append(
            _card(
                label,
                f"{value:.1f}" if value is not None else "Not enough text",
                "grade" if value is not None else "",
                readability.describe_grade(value),
                band_for_grade(value).key,
                value is None,
            )
        )

    long_count = sum(
        1 for sentence in analysis.get("sentences", []) if sentence.get("words", 0) > 20
    )
    sentences = analysis.get("sentences", [])
    difficult = sum(
        1 for sentence in sentences if sentence.get("band") in readability.DIFFICULT_BANDS
    )

    strip = (
        '<div class="rs-strip">'
        f'<div class="rs-stat"><span class="rs-stat-label">Words</span>'
        f'<span class="rs-stat-value">{analysis.get("word_count", 0):,}</span></div>'
        f'<div class="rs-stat"><span class="rs-stat-label">Sentences</span>'
        f'<span class="rs-stat-value">{analysis.get("sentence_count", 0):,}</span></div>'
        f'<div class="rs-stat"><span class="rs-stat-label">Words / sentence</span>'
        f'<span class="rs-stat-value">{analysis.get("avg_sentence_length", 0):.1f}</span></div>'
        f'<div class="rs-stat"><span class="rs-stat-label">Difficult sentences</span>'
        f'<span class="rs-stat-value">{difficult} of {len(sentences)}</span></div>'
        "</div>"
    )

    note = ""
    if long_count:
        note = (
            f'<p class="rs-note">{plural(long_count, "sentence")} run past 20 words - '
            "see the suggestions below.</p>"
        )

    return f'<div class="rs-cards">{"".join(cards)}</div>{strip}{note}'


def render_results_header(analysis: dict) -> str:
    title = html.escape(analysis.get("title") or "Untitled analysis")
    when = humanise_timestamp(analysis.get("created_at"))
    analysis_id = analysis.get("id")
    id_text = f"Analysis #{analysis_id}" if analysis_id else "Current analysis"
    return (
        '<div class="rs-result-head">'
        f"<h2>{title}</h2>"
        f'<p class="rs-result-meta">{id_text} - scored {html.escape(when)}</p>'
        "</div>"
    )


def render_empty_results() -> str:
    return (
        '<div class="rs-empty">'
        '<p class="rs-empty-title">No analysis open yet</p>'
        '<p class="rs-empty-body">Paste a page into the Analyze tab and press '
        "Analyze, or open one of your saved analyses from History. The four "
        "scores, sentence highlighting, charts and suggestions all appear here.</p>"
        "</div>"
    )
