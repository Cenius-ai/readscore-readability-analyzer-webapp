"""Grade-level charts, rendered server-side as inline SVG.

matplotlib draws the figures on the server and the SVG is embedded in the page,
so the charts need no client-side charting library, no CDN and no websocket.
Series colours are hex (never oklch), each at least 3:1 against the card.
"""

from __future__ import annotations

import io
import logging
import re

import matplotlib

matplotlib.use("Agg")

from matplotlib.backends.backend_svg import FigureCanvasSVG  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

from app import readability  # noqa: E402
from app.ui.theme import TOKENS  # noqa: E402

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = ["Inter", "DejaVu Sans", "sans-serif"]

METRIC_COLOURS = {
    "flesch_reading_ease": TOKENS["chart_1"],
    "flesch_kincaid_grade": TOKENS["chart_2"],
    "gunning_fog": TOKENS["chart_3"],
    "smog": TOKENS["chart_4"],
}

BAND_COLOURS = {
    "easy": TOKENS["band_easy_rule"],
    "fairly-easy": TOKENS["band_fairly_easy_rule"],
    "difficult": TOKENS["band_difficult_rule"],
    "very-difficult": TOKENS["band_very_difficult_rule"],
}

BAND_TICKS = {
    "easy": "Easy",
    "fairly-easy": "Fairly\neasy",
    "difficult": "Difficult",
    "very-difficult": "Very\ndifficult",
}

AXIS_TEXT = TOKENS["muted_foreground"]
GRID = "#e3e8ee"


def _figure_to_svg(figure: Figure) -> str:
    buffer = io.StringIO()
    FigureCanvasSVG(figure).print_svg(buffer)
    svg = buffer.getvalue()
    svg = svg[svg.find("<svg") :]
    return re.sub(r"<metadata>.*?</metadata>\s*", "", svg, flags=re.DOTALL)


def _style_axes(axes) -> None:
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color(TOKENS["border"])
    axes.tick_params(colors=AXIS_TEXT, labelsize=8.5, length=0)
    axes.set_axisbelow(True)


def metric_chart_svg(levels: list[dict]) -> str:
    """Four metrics projected onto one shared grade axis."""
    ordered = list(reversed(levels))
    labels = [level["label"] for level in ordered]
    values = [level["grade"] or 0.0 for level in ordered]
    colours = [METRIC_COLOURS.get(level["key"], TOKENS["chart_1"]) for level in ordered]

    figure = Figure(figsize=(5.6, 2.35), dpi=130)
    axes = figure.add_subplot(111)
    axes.barh(labels, values, color=colours, height=0.58)
    axes.set_xlim(0, max(18.0, max(values) + 2.5))
    axes.set_xlabel("Grade level equivalent", fontsize=8.5, color=AXIS_TEXT, labelpad=6)
    axes.xaxis.grid(True, color=GRID, linewidth=0.8)
    _style_axes(axes)
    axes.tick_params(axis="y", labelsize=9.5)
    for tick in axes.get_yticklabels():
        tick.set_color(TOKENS["foreground"])

    for position, level in enumerate(ordered):
        if level["grade"] is None:
            axes.text(
                0.4,
                position,
                "not enough text",
                va="center",
                ha="left",
                fontsize=8.5,
                color=AXIS_TEXT,
            )
        else:
            label = (
                f"{level['display']} ease"
                if level["key"] == "flesch_reading_ease"
                else f"{level['display']}"
            )
            axes.text(
                level["grade"] + 0.28,
                position,
                label,
                va="center",
                ha="left",
                fontsize=8.5,
                color=TOKENS["foreground"],
            )
    figure.tight_layout(pad=0.45)
    return _figure_to_svg(figure)


def band_chart_svg(counts: dict[str, int]) -> str:
    """How many sentences fall into each difficulty band."""
    keys = [band.key for band in readability.BANDS]
    values = [counts.get(key, 0) for key in keys]
    labels = [BAND_TICKS[key] for key in keys]
    colours = [BAND_COLOURS[key] for key in keys]

    figure = Figure(figsize=(5.6, 2.35), dpi=130)
    axes = figure.add_subplot(111)
    bars = axes.bar(range(len(keys)), values, color=colours, width=0.56)
    axes.set_xticks(range(len(keys)))
    axes.set_xticklabels(labels, fontsize=8.5, color=TOKENS["foreground"])
    axes.set_ylim(0, max(4, max(values) + 1.4))
    axes.set_yticks(range(0, max(4, max(values) + 1), max(1, (max(values) + 1) // 4 or 1)))
    axes.set_ylabel("Sentences", fontsize=8.5, color=AXIS_TEXT, labelpad=6)
    axes.yaxis.grid(True, color=GRID, linewidth=0.8)
    _style_axes(axes)

    for bar, value in zip(bars, values):
        axes.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.12,
            str(value),
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=TOKENS["foreground"],
        )
    figure.tight_layout(pad=0.45)
    return _figure_to_svg(figure)


def _empty_state() -> str:
    return (
        '<div class="rs-panel">'
        '<div class="rs-section-head">'
        '<h3 class="rs-section-title">Grade level charts</h3>'
        '<p class="rs-section-sub">Metric comparison and sentence distribution</p>'
        "</div>"
        '<div class="rs-empty">'
        '<p class="rs-empty-title">Run an analysis to see the grade-level chart</p>'
        '<p class="rs-empty-body">The left chart lines the four metrics up on one grade '
        "axis; the right chart counts how many sentences land in each difficulty band. "
        "Load a sample in the Analyze tab to fill both.</p>"
        "</div>"
        "</div>"
    )


def render_charts(analysis: dict | None) -> str:
    """Both charts plus their captions, or a friendly empty state."""
    if not analysis:
        return _empty_state()

    levels = readability.metric_grade_levels(analysis.get("scores", {}))
    counts = readability.sentence_band_counts(analysis.get("sentences", []))

    return (
        '<div class="rs-panel">'
        '<div class="rs-section-head">'
        '<h3 class="rs-section-title">Grade level charts</h3>'
        '<p class="rs-section-sub">One shared grade axis, one band distribution</p>'
        "</div>"
        '<div class="rs-charts">'
        '<div class="rs-chart">'
        '<p class="rs-chart-title">Metric comparison</p>'
        f"{metric_chart_svg(levels)}"
        '<p class="rs-chart-note">Flesch Reading Ease is inverted (higher is easier), so '
        "its bar shows the grade equivalent of that ease score.</p>"
        "</div>"
        '<div class="rs-chart">'
        '<p class="rs-chart-title">Sentence difficulty distribution</p>'
        f"{band_chart_svg(counts)}"
        '<p class="rs-chart-note">Counts come from scoring every sentence on its own. '
        "Long, clause-heavy sentences are what move the bars to the right.</p>"
        "</div>"
        "</div>"
        "</div>"
    )
