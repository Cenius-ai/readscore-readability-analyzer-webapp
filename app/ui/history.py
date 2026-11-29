"""Saved-analysis history: the table rows, the picker labels and the states."""

from __future__ import annotations

import html

from app.ui.formatting import format_score, humanise_timestamp

HISTORY_HEADERS = ["Title", "Words", "Flesch ease", "Scored"]


def table_rows(rows) -> list[list[str]]:
    return [
        [
            row["title"],
            f"{row['word_count']:,}",
            format_score(row["flesch_reading_ease"]),
            humanise_timestamp(row["created_at"]),
        ]
        for row in rows
    ]


def picker_choices(rows) -> list[tuple[str, str]]:
    """(label, value) pairs - Gradio dropdowns accept the tuple form."""
    return [
        (f"{row['title']} - {humanise_timestamp(row['created_at'])}", str(row["id"]))
        for row in rows
    ]


def render_table(rows) -> str:
    """A dense, semantic table of the signed-in user's saved analyses."""
    if not rows:
        return render_empty_history()

    body = "".join(
        "<tr>"
        f'<td class="rs-history-title">{html.escape(title)}</td>'
        f'<td class="rs-num">{words}</td>'
        f'<td class="rs-num">{ease}</td>'
        f'<td class="rs-when">{html.escape(scored)}</td>'
        "</tr>"
        for title, words, ease, scored in table_rows(rows)
    )
    numeric = {"Words", "Flesch ease"}
    headers = "".join(
        '<th scope="col" class="rs-num">{}</th>'.format(header)
        if header in numeric
        else '<th scope="col">{}</th>'.format(header)
        for header in HISTORY_HEADERS
    )
    return (
        '<div class="rs-table-scroll">'
        f'<table class="rs-history-table"><thead><tr>{headers}</tr></thead>'
        f"<tbody>{body}</tbody></table>"
        "</div>"
    )


def render_empty_history() -> str:
    return (
        '<div class="rs-empty">'
        '<p class="rs-empty-title">No saved analyses yet</p>'
        '<p class="rs-empty-body">Every analysis you run is stored here. Paste a page '
        "into the Analyze tab to create your first one - it stays available after a "
        "reload.</p>"
        "</div>"
    )


def render_status(message: str | None, tone: str = "ok") -> str:
    if not message:
        return ""
    return f'<p class="rs-message" data-tone="{html.escape(tone)}">{html.escape(message)}</p>'
