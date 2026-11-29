"""The Gradio workspace: header, three tabs and every event wiring.

Each handler resolves the signed-in user from the session cookie on the request
itself, so a reload keeps the session and no handler ever trusts a client-sent
user id.
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from functools import partial
from http.cookies import CookieError, SimpleCookie

import gradio as gr

from app import auth, config, readability, repository, samples
from app.ui import analyze, charts, highlight, history, scores, suggestions

DEFAULT_THRESHOLD = config.DEFAULT_LONG_SENTENCE_WORDS


# --------------------------------------------------------------------------- #
# Session helpers
# --------------------------------------------------------------------------- #
def current_user(request: gr.Request | None):
    """Resolve the signed-in user from the request cookie (server-side)."""
    if request is None:
        return None
    header = request.headers.get("cookie")
    if not header:
        return None
    jar = SimpleCookie()
    try:
        jar.load(header)
    except CookieError:
        return None
    morsel = jar.get(config.SESSION_COOKIE_NAME)
    return auth.resolve_session(morsel.value if morsel else None)


def expired_message() -> str:
    return (
        '<p class="rs-message" data-tone="error">Your session expired - '
        '<a href="/login">sign in again</a> to keep scoring.</p>'
    )


def error_message(message: str) -> str:
    return f'<p class="rs-message" data-tone="error">{html.escape(message)}</p>'


def ok_message(message: str) -> str:
    return f'<p class="rs-message" data-tone="ok">{html.escape(message)}</p>'


def render_identity(user) -> str:
    if user is None:
        return '<div class="rs-identity">Not signed in</div>'
    name = html.escape(user["display_name"] or user["username"])
    return (
        '<div class="rs-identity">'
        f"<span>Signed in as <strong>{name}</strong></span>"
        '<a class="rs-signout" href="/logout">Sign out</a>'
        "</div>"
    )


# --------------------------------------------------------------------------- #
# Render bundles
# --------------------------------------------------------------------------- #
def render_results(
    analysis: dict, only_difficult: bool = False, threshold: int = DEFAULT_THRESHOLD
) -> tuple[str, str, str, str, str]:
    """(header, cards, highlight, charts, suggestions) for one analysis."""
    sentences = analysis.get("sentences", [])
    return (
        scores.render_results_header(analysis),
        scores.render_score_cards(analysis),
        highlight.render_highlight(sentences, only_difficult),
        charts.render_charts(analysis),
        suggestions.render_suggestions(sentences, int(threshold)),
    )


def empty_results() -> tuple[str, str, str, str, str]:
    return (
        scores.render_empty_results(),
        "",
        "",
        charts.render_charts(None),
        "",
    )


def history_bundle(rows) -> tuple[str, object]:
    """(rendered table, dropdown update) for the History tab."""
    choices = history.picker_choices(rows)
    picker = gr.update(choices=choices, value=choices[0][1] if choices else None)
    return history.render_table(rows), picker


# --------------------------------------------------------------------------- #
# Handlers
# --------------------------------------------------------------------------- #
def load_sample(sample_id: str):
    """Fill the paste box with a bundled sample and refresh its counter."""
    sample = samples.get_sample(sample_id)
    text = sample.text if sample else ""
    return text, analyze.counter_html(text), gr.update(interactive=bool(text))


def on_counter(text: str | None) -> tuple[str, object]:
    body = text or ""
    _, _, ready = analyze.word_stats(body)
    return analyze.counter_html(body), gr.update(interactive=ready)


def begin_analyze() -> tuple[object, str]:
    return (
        gr.update(value="Analyzing...", interactive=False),
        '<p class="rs-message" data-tone="info">Scoring the document and every '
        "sentence in it...</p>",
    )


def on_analyze(paste_value: str | None, threshold: float, request: gr.Request):
    keep = (gr.update(),) * 5
    if current_user(request) is None:
        return (
            gr.update(),
            gr.update(interactive=bool((paste_value or "").strip())),
            expired_message(),
            *keep,
            gr.update(),
            gr.update(),
            gr.update(),
            gr.update(),
            gr.update(),
        )

    result = readability.analyze_text(paste_value)
    button_idle = gr.update(value="Analyze text", interactive=True)
    if not result.ok:
        no_history = (gr.update(),) * 3
        return (
            gr.update(),
            button_idle,
            error_message(result.error or "That text could not be scored."),
            *keep,
            gr.update(),
            gr.update(),
            *no_history,
        )

    user_id = int(current_user(request)["id"])
    analysis_id = repository.save_analysis(user_id, result)
    row = repository.get_analysis(user_id, analysis_id)
    analysis = repository.analysis_to_dict(row)
    rows = repository.list_analyses(user_id)
    table, picker = history_bundle(rows)
    return (
        analysis,
        button_idle,
        ok_message(f'Saved "{analysis["title"]}" as analysis #{analysis_id}.'),
        *render_results(analysis, False, int(threshold)),
        gr.update(value=False),
        gr.update(selected="results"),
        table,
        picker,
        history.render_status("Analysis saved to your history.", "ok"),
    )


def on_toggle(only_difficult: bool, analysis: dict | None) -> str:
    if not analysis:
        return ""
    return highlight.render_highlight(analysis.get("sentences", []), bool(only_difficult))


def on_threshold(threshold: float, analysis: dict | None) -> str:
    if not analysis:
        return ""
    return suggestions.render_suggestions(
        analysis.get("sentences", []), int(threshold or DEFAULT_THRESHOLD)
    )


def on_load(request: gr.Request):
    user = current_user(request)
    first_sample = samples.SAMPLES[0].text
    if user is None:
        return (
            render_identity(None),
            None,
            "",
            analyze.counter_html(""),
            expired_message(),
            *empty_results(),
            gr.update(value=False),
            history.render_empty_history(),
            gr.update(choices=[], value=None),
            history.render_status("Sign in to see your saved analyses.", "info"),
        )

    user_id = int(user["id"])
    rows = repository.list_analyses(user_id)
    table, picker = history_bundle(rows)
    latest = repository.latest_analysis(user_id)
    results = render_results(repository.analysis_to_dict(latest)) if latest else empty_results()
    status = (
        history.render_status(f"{len(rows)} saved analyses.", "info")
        if rows
        else history.render_empty_history()
    )
    return (
        render_identity(user),
        repository.analysis_to_dict(latest) if latest else None,
        first_sample,
        analyze.counter_html(first_sample),
        analyze.INTRO_MESSAGE,
        *results,
        gr.update(value=False),
        table,
        picker,
        status,
    )


def _open_analysis(user, picker_value) -> dict | None:
    if user is None or not picker_value:
        return None
    try:
        analysis_id = int(picker_value)
    except (TypeError, ValueError):
        return None
    row = repository.get_analysis(int(user["id"]), analysis_id)
    return repository.analysis_to_dict(row) if row else None


def on_open(picker_value: str | None, request: gr.Request):
    user = current_user(request)
    analysis = _open_analysis(user, picker_value)
    if analysis is None:
        return (
            gr.update(),
            *((gr.update(),) * 5),
            gr.update(),
            gr.update(),
            history.render_status("Pick a saved analysis to open.", "error"),
        )
    return (
        analysis,
        *render_results(analysis),
        gr.update(value=False),
        gr.update(selected="results"),
        history.render_status(f'Opened "{analysis["title"]}".', "ok"),
    )


def on_delete_request() -> object:
    return gr.update(visible=True)


def on_delete_cancel() -> object:
    return gr.update(visible=False)


def on_delete_confirm(picker_value: str | None, analysis: dict | None, request: gr.Request):
    user = current_user(request)
    hidden = gr.update(visible=False)
    no_results = (gr.update(),) * 5
    if user is None or not picker_value:
        return (
            hidden,
            gr.update(),
            *no_results,
            gr.update(),
            gr.update(),
            history.render_status("Pick a saved analysis to delete.", "error"),
        )

    try:
        analysis_id = int(picker_value)
    except (TypeError, ValueError):
        analysis_id = 0

    deleted = repository.delete_analysis(int(user["id"]), analysis_id)
    rows = repository.list_analyses(int(user["id"]))
    table, picker = history_bundle(rows)

    if not deleted:
        return (
            hidden,
            gr.update(),
            *no_results,
            table,
            picker,
            history.render_status("That analysis was already removed.", "error"),
        )

    still_open = analysis is not None and int(analysis.get("id") or 0) == analysis_id
    results = empty_results() if still_open else no_results
    return (
        hidden,
        None if still_open else gr.update(),
        *results,
        table,
        picker,
        history.render_status("Analysis deleted.", "ok"),
    )


# --------------------------------------------------------------------------- #
# Component tree
# --------------------------------------------------------------------------- #
@dataclass
class Workspace:
    blocks: gr.Blocks
    analysis_state: gr.State
    identity: gr.HTML
    tabs: gr.Tabs
    tab: analyze.AnalyzeTab
    results_header: gr.HTML
    score_cards: gr.HTML
    only_difficult: gr.Checkbox
    highlight_html: gr.HTML
    charts_html: gr.HTML
    threshold: gr.Slider
    suggestions_html: gr.HTML
    history_table: gr.HTML
    history_picker: gr.Dropdown
    open_button: gr.Button
    delete_button: gr.Button
    confirm_group: gr.Group
    confirm_yes: gr.Button
    confirm_no: gr.Button
    history_status: gr.HTML
    sample_buttons: dict[str, gr.Button] = field(default_factory=dict)


BRAND_HTML = (
    '<div class="brand">'
    '<span class="brand-mark" aria-hidden="true">R</span>'
    "<span><span class=\"brand-name\">Readscore</span>"
    '<span class="brand-sub">Readability analyzer</span></span>'
    "</div>"
)


def build_workspace() -> Workspace:
    with gr.Blocks(
        title="Readscore - Readability Analyzer",
        analytics_enabled=False,
        fill_width=False,
    ) as blocks:
        analysis_state = gr.State(None)

        with gr.Row(elem_classes=["rs-header"]):
            gr.HTML(BRAND_HTML)
            identity = gr.HTML(render_identity(None))

        with gr.Tabs(selected="analyze", elem_classes=["rs-tabs"]) as tabs:
            with gr.Tab("Analyze", id="analyze"):
                tab = analyze.build_analyze_tab()
                sample_buttons = tab.sample_buttons

            with gr.Tab("Results", id="results"):
                results_header = gr.HTML(scores.render_empty_results())
                score_cards = gr.HTML("")
                only_difficult = gr.Checkbox(
                    label="Only difficult sentences",
                    value=False,
                    container=False,
                    elem_classes=["rs-choice"],
                )
                highlight_html = gr.HTML("")
                charts_html = gr.HTML(charts.render_charts(None))
                threshold = gr.Slider(
                    minimum=config.LONG_SENTENCE_MIN,
                    maximum=config.LONG_SENTENCE_MAX,
                    value=DEFAULT_THRESHOLD,
                    step=1,
                    label="Long-sentence threshold (words)",
                    elem_classes=["rs-slider"],
                )
                suggestions_html = gr.HTML("")

            with gr.Tab("History", id="history"):
                gr.HTML(
                    '<div class="rs-section-head">'
                    '<h3 class="rs-section-title">Saved analyses</h3>'
                    '<p class="rs-section-sub">Newest first - open one to restore its '
                    "scores, highlighting, charts and suggestions</p></div>"
                )
                history_table = gr.HTML(
                    history.render_empty_history(), elem_classes=["rs-history"]
                )
                with gr.Row():
                    history_picker = gr.Dropdown(
                        choices=[],
                        value=None,
                        label="Selected analysis",
                        interactive=True,
                        scale=6,
                        min_width=220,
                    )
                    open_button = gr.Button("Open selected", variant="primary", scale=1)
                    delete_button = gr.Button("Delete selected", variant="secondary", scale=1)
                with gr.Group(visible=False) as confirm_group:
                    gr.HTML(
                        '<p class="rs-message" data-tone="error">Delete the selected '
                        "analysis? This cannot be undone.</p>"
                    )
                    with gr.Row():
                        confirm_yes = gr.Button("Yes, delete it", variant="secondary")
                        confirm_no = gr.Button("Cancel", variant="secondary")
                history_status = gr.HTML("")

        gr.HTML(
            '<p class="rs-note">Readscore scores English text with the textstat library: '
            "Flesch Reading Ease, Flesch-Kincaid Grade, Gunning Fog and SMOG. Everything "
            "runs locally in this process - no text leaves the machine.</p>"
        )

        workspace = Workspace(
            blocks=blocks,
            analysis_state=analysis_state,
            identity=identity,
            tabs=tabs,
            tab=tab,
            results_header=results_header,
            score_cards=score_cards,
            only_difficult=only_difficult,
            highlight_html=highlight_html,
            charts_html=charts_html,
            threshold=threshold,
            suggestions_html=suggestions_html,
            history_table=history_table,
            history_picker=history_picker,
            open_button=open_button,
            delete_button=delete_button,
            confirm_group=confirm_group,
            confirm_yes=confirm_yes,
            confirm_no=confirm_no,
            history_status=history_status,
            sample_buttons=sample_buttons,
        )
        wire_events(workspace)
    return workspace


def wire_events(workspace: Workspace) -> None:
    ws = workspace

    blocks_load_outputs = [
        ws.identity,
        ws.analysis_state,
        ws.tab.paste,
        ws.tab.counter,
        ws.tab.message,
        ws.results_header,
        ws.score_cards,
        ws.highlight_html,
        ws.charts_html,
        ws.suggestions_html,
        ws.only_difficult,
        ws.history_table,
        ws.history_picker,
        ws.history_status,
    ]
    ws.blocks.load(on_load, inputs=None, outputs=blocks_load_outputs, show_progress="hidden")

    ws.tab.paste.input(
        on_counter,
        inputs=[ws.tab.paste],
        outputs=[ws.tab.counter, ws.tab.analyze_button],
        trigger_mode="always_last",
        show_progress="hidden",
    )

    for sample_id, button in ws.sample_buttons.items():
        button.click(
            partial(load_sample, sample_id),
            inputs=None,
            outputs=[ws.tab.paste, ws.tab.counter, ws.tab.analyze_button],
            show_progress="hidden",
        )

    analyze_outputs = [
        ws.analysis_state,
        ws.tab.analyze_button,
        ws.tab.message,
        ws.results_header,
        ws.score_cards,
        ws.highlight_html,
        ws.charts_html,
        ws.suggestions_html,
        ws.only_difficult,
        ws.tabs,
        ws.history_table,
        ws.history_picker,
        ws.history_status,
    ]
    ws.tab.analyze_button.click(
        begin_analyze,
        inputs=None,
        outputs=[ws.tab.analyze_button, ws.tab.message],
        queue=False,
        show_progress="hidden",
    ).then(
        on_analyze,
        inputs=[ws.tab.paste, ws.threshold],
        outputs=analyze_outputs,
        show_progress="hidden",
    )

    ws.only_difficult.change(
        on_toggle,
        inputs=[ws.only_difficult, ws.analysis_state],
        outputs=[ws.highlight_html],
        show_progress="hidden",
    )

    ws.threshold.change(
        on_threshold,
        inputs=[ws.threshold, ws.analysis_state],
        outputs=[ws.suggestions_html],
        trigger_mode="always_last",
        show_progress="hidden",
    )

    ws.open_button.click(
        on_open,
        inputs=[ws.history_picker],
        outputs=[
            ws.analysis_state,
            ws.results_header,
            ws.score_cards,
            ws.highlight_html,
            ws.charts_html,
            ws.suggestions_html,
            ws.only_difficult,
            ws.tabs,
            ws.history_status,
        ],
        show_progress="hidden",
    )

    ws.delete_button.click(
        on_delete_request, inputs=None, outputs=[ws.confirm_group], show_progress="hidden"
    )
    ws.confirm_no.click(
        on_delete_cancel, inputs=None, outputs=[ws.confirm_group], show_progress="hidden"
    )
    ws.confirm_yes.click(
        on_delete_confirm,
        inputs=[ws.history_picker, ws.analysis_state],
        outputs=[
            ws.confirm_group,
            ws.analysis_state,
            ws.results_header,
            ws.score_cards,
            ws.highlight_html,
            ws.charts_html,
            ws.suggestions_html,
            ws.history_table,
            ws.history_picker,
            ws.history_status,
        ],
        show_progress="hidden",
    )


def build_ui() -> gr.Blocks:
    return build_workspace().blocks
