"""The Analyze tab: paste box, live counter, sample chips and the submit control."""

from __future__ import annotations

from dataclasses import dataclass, field

import gradio as gr
import textstat

from app import config, samples
from app.ui.formatting import plural

IDEAS = (
    ("F", "Flesch Reading Ease", "0-100, higher is easier. 60-70 is plain English."),
    ("K", "Flesch-Kincaid Grade", "The US school grade needed to read the text once."),
    ("G", "Gunning Fog", "Grade level from sentence length and complex words."),
    ("S", "SMOG Index", "Grade level from polysyllabic words; 12+ is dense."),
)

INTRO_MESSAGE = (
    '<p class="rs-message" data-tone="info">Paste your text, or load one of the three '
    "samples below. Nothing is saved until you press Analyze.</p>"
)


def word_stats(text: str | None) -> tuple[int, int, bool]:
    """(words, characters, ready-to-analyze) for a block of text."""
    body = text or ""
    words = textstat.lexicon_count(body) if body.strip() else 0
    characters = len(body)
    ready = words >= config.MIN_WORDS and characters <= config.MAX_CHARS
    return words, characters, ready


def counter_html(text: str | None) -> str:
    """Live character and word counter under the paste box."""
    words, characters, ready = word_stats(text)
    body = text or ""
    state = "ready" if ready else "idle"

    if characters > config.MAX_CHARS:
        verdict = (
            f"{characters - config.MAX_CHARS:,} characters over the limit - trim before "
            "analyzing"
        )
    elif words < config.MIN_WORDS:
        verdict = (
            f"{plural(config.MIN_WORDS - words, 'more word')} needed to reach the "
            f"{config.MIN_WORDS}-word minimum"
        )
    else:
        verdict = "Ready to analyze"

    return (
        f'<div class="rs-counter" data-state="{state}">'
        f"<span><strong>{words:,}</strong> words</span>"
        f"<span><strong>{characters:,}</strong> characters</span>"
        f"<span>{verdict}</span>"
        "</div>"
    )


def metric_reference_html() -> str:
    items = "".join(
        f'<li><span class="icon" aria-hidden="true">{key}</span>'
        f'<p class="rs-metric-name">{name}</p>'
        f'<p class="rs-metric-desc">{description}</p></li>'
        for key, name, description in IDEAS
    )
    return (
        '<div class="rs-panel rs-panel--tint">'
        '<div class="rs-section-head">'
        '<h3 class="rs-section-title">What gets measured</h3>'
        '<p class="rs-section-sub">All four come from textstat</p>'
        "</div>"
        f'<ul class="rs-metric-list">{items}</ul>'
        '<p class="rs-note">Every sentence is also scored on its own so you can see '
        "which lines are doing the damage - and how to split them.</p>"
        "</div>"
    )


@dataclass
class AnalyzeTab:
    paste: gr.Textbox
    counter: gr.HTML
    message: gr.HTML
    analyze_button: gr.Button
    sample_buttons: dict[str, gr.Button] = field(default_factory=dict)


def build_analyze_tab() -> AnalyzeTab:
    with gr.Row():
        gr.HTML(
            '<div class="rs-section-head">'
            '<h3 class="rs-section-title">Paste a document</h3>'
            '<p class="rs-section-sub">English prose, 40 words minimum, '
            f"{config.MAX_CHARS:,} characters maximum</p>"
            "</div>"
        )

    with gr.Row(equal_height=False):
        with gr.Column(scale=7, min_width=320):
            paste = gr.Textbox(
                label="Your text",
                placeholder=(
                    "Paste a page, a changelog, a lesson plan or a release note here..."
                ),
                lines=14,
                max_lines=26,
                elem_id="rs-paste-box",
                container=True,
            )
            counter = gr.HTML(counter_html(""))
            with gr.Row(elem_classes=["rs-samples"]):
                buttons = {}
                for sample in samples.SAMPLES:
                    buttons[sample.id] = gr.Button(
                        f"Load sample: {sample.title}",
                        variant="secondary",
                        size="sm",
                        min_width=120,
                    )
            analyze_button = gr.Button(
                "Analyze text",
                variant="primary",
                elem_id="rs-analyze-button",
                interactive=True,
            )
            gr.HTML(
                f'<p class="rs-hint">Readscore scores the whole document and every '
                f"sentence in it. Analyses are saved to your history automatically.</p>"
            )
            message = gr.HTML(INTRO_MESSAGE)

        with gr.Column(scale=5, min_width=280):
            gr.HTML(metric_reference_html())

    return AnalyzeTab(
        paste=paste,
        counter=counter,
        message=message,
        analyze_button=analyze_button,
        sample_buttons=buttons,
    )
