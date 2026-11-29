"""The committed design direction, expressed once.

Palette tokens, the two typefaces (vendored locally - no remote font service),
the single elevation and the spacing scale all live in ``assets/style.css``.
This module binds the same values into Gradio's theme so the workspace and the
sign-in page are unmistakably the same product.
"""

from __future__ import annotations

import gradio as gr

from app import config

FONT_HEADING = "Schibsted Grotesk"
FONT_BODY = "Inter"

TOKENS = {
    "card": "#fcffff",
    "ring": "#bd9121",
    "muted": "#e8edf5",
    "accent": "#bd9121",
    "border": "#d9dfe6",
    "primary": "#132030",
    "on_accent": "#111111",
    "secondary": "#e8edf5",
    "background": "#f5fbff",
    "foreground": "#0b131d",
    "on_primary": "#ffffff",
    "destructive": "#c9302d",
    "on_destructive": "#ffffff",
    "muted_foreground": "#5a6471",
    "accent_ink": "#7a5c0d",
    "surface_tint": "#f7f4ec",
    "chart_1": "#a87f16",
    "chart_2": "#0072b2",
    "chart_3": "#d55e00",
    "chart_4": "#009e73",
    "band_easy": "#e6f2ea",
    "band_easy_rule": "#3f7d54",
    "band_fairly_easy": "#f5efdc",
    "band_fairly_easy_rule": "#a87f16",
    "band_difficult": "#fbeadb",
    "band_difficult_rule": "#c46a1e",
    "band_very_difficult": "#fbe4e3",
    "band_very_difficult_rule": "#c9302d",
}

ELEVATION = "0 1px 3px rgba(0, 0, 0, 0.06)"


def build_theme() -> gr.themes.Base:
    """Gradio theme bound to the committed palette (hex, never oklch)."""
    theme = gr.themes.Base(
        font=[FONT_BODY, "system-ui", "sans-serif"],
        font_mono=["ui-monospace", "Cascadia Mono", "Menlo", "monospace"],
    )
    return theme.set(
        body_background_fill=TOKENS["background"],
        body_text_color=TOKENS["foreground"],
        body_text_color_subdued=TOKENS["muted_foreground"],
        background_fill_primary=TOKENS["card"],
        background_fill_secondary=TOKENS["secondary"],
        border_color_primary=TOKENS["border"],
        block_background_fill=TOKENS["card"],
        block_border_color=TOKENS["border"],
        block_border_width="0px",
        block_radius="12px",
        block_shadow="none",
        block_title_text_color=TOKENS["foreground"],
        block_title_text_weight="600",
        block_label_text_color=TOKENS["muted_foreground"],
        panel_background_fill=TOKENS["card"],
        panel_border_color=TOKENS["border"],
        button_primary_background_fill=TOKENS["primary"],
        button_primary_background_fill_hover="#1d3149",
        button_primary_text_color=TOKENS["on_primary"],
        button_primary_border_color=TOKENS["primary"],
        button_secondary_background_fill=TOKENS["card"],
        button_secondary_background_fill_hover=TOKENS["secondary"],
        button_secondary_text_color=TOKENS["foreground"],
        button_secondary_border_color=TOKENS["border"],
        input_background_fill="#ffffff",
        input_border_color=TOKENS["border"],
        input_border_color_focus=TOKENS["accent"],
        input_placeholder_color="#8b95a3",
        checkbox_background_color_selected=TOKENS["accent"],
        checkbox_border_color_selected=TOKENS["accent"],
        slider_color=TOKENS["accent"],
        color_accent=TOKENS["accent"],
        link_text_color=TOKENS["accent_ink"],
        link_text_color_hover=TOKENS["foreground"],
        table_even_background_fill=TOKENS["card"],
        table_odd_background_fill=TOKENS["surface_tint"],
        table_border_color=TOKENS["border"],
        table_text_color=TOKENS["foreground"],
        shadow_drop=ELEVATION,
        shadow_drop_lg=ELEVATION,
    )


def load_css() -> str:
    """The single stylesheet, shared verbatim with the sign-in page."""
    return (config.ASSETS_DIR / "style.css").read_text(encoding="utf-8")


def head_html() -> str:
    """Extra <head> content: local icon, local fonts, no remote requests."""
    return (
        '<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml" />'
        '<link rel="preload" href="/assets/fonts/inter.woff2" as="font" '
        'type="font/woff2" crossorigin="anonymous" />'
        '<link rel="preload" href="/assets/fonts/schibsted-grotesk.woff2" as="font" '
        'type="font/woff2" crossorigin="anonymous" />'
        '<meta name="theme-color" content="#f5fbff" />'
    )
