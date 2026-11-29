"""UI renderers and the Gradio handlers that feed them."""

from __future__ import annotations

import gradio as gr
import pytest
from starlette.requests import Request as StarletteRequest

from app import auth, config, repository, seed
from app.samples import SAMPLES
from app.ui import analyze, charts, highlight, history, scores, suggestions
from app.ui import layout


@pytest.fixture()
def analysis(seeded):
    user = repository.find_user("cenius")
    row = repository.list_analyses(int(user["id"]))[0]
    return repository.analysis_to_dict(repository.get_analysis(int(user["id"]), row["id"]))


def signed_in_request(monkeypatch) -> gr.Request:
    """A Gradio request carrying a live session cookie."""
    seed.seed()
    user = repository.find_user("cenius")
    token = auth.create_session(int(user["id"]))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/app/",
        "raw_path": b"/app/",
        "query_string": b"",
        "scheme": "http",
        "server": ("testserver", 80),
        "client": ("testclient", 12345),
        "root_path": "",
        "headers": [
            (b"cookie", f"{config.SESSION_COOKIE_NAME}={token}".encode()),
            (b"host", b"testserver"),
        ],
    }
    return gr.Request(request=StarletteRequest(scope))


def anonymous_request() -> gr.Request:
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "path": "/app/",
        "raw_path": b"/app/",
        "query_string": b"",
        "scheme": "http",
        "server": ("testserver", 80),
        "client": ("testclient", 12345),
        "root_path": "",
        "headers": [(b"host", b"testserver")],
    }
    return gr.Request(request=StarletteRequest(scope))


# --------------------------------------------------------------------------- #
# Renderers
# --------------------------------------------------------------------------- #
def test_score_cards_show_all_four_metrics(analysis):
    markup = scores.render_score_cards(analysis)

    assert "Flesch Reading Ease" in markup
    assert "Flesch-Kincaid Grade" in markup
    assert "Gunning Fog" in markup
    assert "SMOG Index" in markup
    assert markup.count('class="rs-card"') == 4
    assert "Words" in markup and "Sentences" in markup
    assert "Words / sentence" in markup
    assert f'{analysis["word_count"]:,}' in markup


def test_score_cards_say_not_enough_text_for_missing_metrics(analysis):
    partial = {**analysis, "scores": {**analysis["scores"], "smog": None}}
    markup = scores.render_score_cards(partial)
    assert "Not enough text" in markup
    assert 'data-empty="true"' in markup


def test_results_header_names_the_document(analysis):
    markup = scores.render_results_header(analysis)
    assert analysis["title"][:18] in markup
    assert f'Analysis #{analysis["id"]}' in markup


def test_empty_results_state(analysis):
    markup = scores.render_empty_results()
    assert "No analysis open yet" in markup


def test_highlight_renders_every_sentence_with_a_band(analysis):
    markup = highlight.render_highlight(analysis["sentences"])

    assert markup.count('class="rs-sentence"') == len(analysis["sentences"])
    for band in ("easy", "fairly-easy", "difficult", "very-difficult"):
        assert band in markup
    assert "Grade 5 and below" in markup
    assert 'title="Grade' in markup


def test_highlight_difficult_only_filter(analysis):
    filtered = highlight.render_highlight(analysis["sentences"], only_difficult=True)
    expected = sum(
        1 for s in analysis["sentences"] if s["band"] in {"difficult", "very-difficult"}
    )
    if expected:
        assert filtered.count('class="rs-sentence"') == expected
        assert "difficult and very difficult only" in filtered
    else:
        assert "No difficult sentences" in filtered


def test_highlight_filter_with_no_difficult_sentences():
    easy_only = [
        {"index": 0, "text": "We read it.", "words": 3, "grade": 1.0, "band": "easy"}
    ]
    markup = highlight.render_highlight(easy_only, only_difficult=True)
    assert "No difficult sentences" in markup


def test_charts_render_two_svgs(analysis):
    markup = charts.render_charts(analysis)
    assert markup.count("<svg") == 2
    assert "Metric comparison" in markup
    assert "Sentence difficulty distribution" in markup
    assert "oklch" not in markup


def test_charts_empty_state_before_any_analysis():
    markup = charts.render_charts(None)
    assert "Run an analysis to see the grade-level chart" in markup
    assert "<svg" not in markup


def test_suggestions_list_long_sentences(analysis):
    markup = suggestions.render_suggestions(analysis["sentences"], threshold=12)
    assert "rs-suggestion" in markup
    assert "Cut at" in markup or "No natural break" in markup


def test_suggestions_positive_message_when_nothing_is_long(analysis):
    markup = suggestions.render_suggestions(analysis["sentences"], threshold=45)
    assert "No long sentences - nice and tight" in markup


def test_history_rows_and_picker(seeded):
    user = repository.find_user("cenius")
    rows = repository.list_analyses(int(user["id"]))

    table = history.table_rows(rows)
    assert len(table) == 5
    assert table[0][0] == rows[0]["title"]
    assert table[0][1] == f"{rows[0]['word_count']:,}"

    choices = history.picker_choices(rows)
    assert len(choices) == 5
    assert choices[0][1] == str(rows[0]["id"])


def test_history_empty_state():
    assert "No saved analyses yet" in history.render_empty_history()


def test_counter_tracks_words_and_readiness():
    assert 'data-state="ready"' in analyze.counter_html(SAMPLES[0].text)
    assert 'data-state="idle"' in analyze.counter_html("too short")


def test_word_stats_matches_the_counter():
    words, characters, ready = analyze.word_stats(SAMPLES[2].text)
    assert words > 100
    assert characters > 500
    assert ready is True


# --------------------------------------------------------------------------- #
# Handlers
# --------------------------------------------------------------------------- #
def test_handlers_reject_anonymous_callers():
    assert len(layout.on_load(anonymous_request())) == 14
    assert len(layout.on_analyze(SAMPLES[0].text, 20, anonymous_request())) == 13
    assert len(layout.on_open("1", anonymous_request())) == 9
    assert len(layout.on_delete_confirm("1", None, anonymous_request())) == 10


def test_on_load_shows_the_identity_and_history(seeded):
    outputs = layout.on_load(signed_in_request(None))

    identity, analysis_state, paste, counter, message = outputs[:5]
    assert "Signed in as" in identity
    assert "Readscore Demo" in identity
    assert isinstance(analysis_state, dict) and analysis_state["id"]
    assert len(paste) > 400
    assert "words" in counter
    assert "Paste your text" in message
    assert 'class="rs-history-table"' in outputs[11]  # rendered history table


def test_load_sample_fills_the_box_and_the_counter():
    text, counter, button = layout.load_sample("lesson-plan")
    assert "water cycle" in text
    assert 'data-state="ready"' in counter
    assert button["interactive"] is True


def test_load_sample_handles_an_unknown_id():
    text, counter, button = layout.load_sample("does-not-exist")
    assert text == ""
    assert 'data-state="idle"' in counter
    assert button["interactive"] is False


def test_on_counter_enables_the_button_only_for_valid_text():
    _, button = layout.on_counter(SAMPLES[0].text)
    assert button["interactive"] is True
    _, button = layout.on_counter("nope")
    assert button["interactive"] is False


def test_on_analyze_persists_and_renders(seeded):
    request = signed_in_request(None)
    before = repository.count_analyses(int(repository.find_user("cenius")["id"]))

    outputs = layout.on_analyze(SAMPLES[1].text, 20, request)

    analysis_state, button, message = outputs[:3]
    assert analysis_state["title"].startswith("Version 2")
    assert button["value"] == "Analyze text"
    assert "Saved" in message
    assert "rs-card" in outputs[4]
    assert "rs-sentence" in outputs[5]
    assert "<svg" in outputs[6]
    after = repository.count_analyses(int(repository.find_user("cenius")["id"]))
    assert after == before + 1


def test_on_analyze_reports_validation_without_saving(seeded):
    request = signed_in_request(None)
    before = repository.count_analyses(int(repository.find_user("cenius")["id"]))

    outputs = layout.on_analyze("Six short words only.", 20, request)

    assert "at least 40 words" in outputs[2]
    after = repository.count_analyses(int(repository.find_user("cenius")["id"]))
    assert after == before


def test_on_toggle_and_threshold_rerender_from_state(analysis):
    filtered = layout.on_toggle(True, analysis)
    assert "rs-sentence" in filtered
    assert layout.on_toggle(True, None) == ""

    rendered = layout.on_threshold(45, analysis)
    assert "No long sentences - nice and tight" in rendered
    assert layout.on_threshold(45, None) == ""


def test_on_open_restores_a_saved_analysis(seeded):
    user = repository.find_user("cenius")
    rows = repository.list_analyses(int(user["id"]))
    target = rows[-1]

    outputs = layout.on_open(str(target["id"]), signed_in_request(None))

    analysis_state = outputs[0]
    assert analysis_state["id"] == target["id"]
    assert target["title"][:12] in outputs[1]
    assert "rs-card" in outputs[2]
    assert outputs[7]["selected"] == "results"


def test_on_delete_confirm_removes_the_row(seeded):
    user = repository.find_user("cenius")
    rows = repository.list_analyses(int(user["id"]))
    target = rows[0]

    outputs = layout.on_delete_confirm(str(target["id"]), None, signed_in_request(None))

    assert repository.get_analysis(int(user["id"]), int(target["id"])) is None
    assert "rs-history-table" in outputs[7]  # remaining rows still render
    assert "deleted" in outputs[9].lower()


def test_history_table_renders_rows_and_escapes_titles(seeded):
    user = repository.find_user("cenius")
    rows = repository.list_analyses(int(user["id"]))
    markup = history.render_table(rows)

    assert markup.count("<tr>") == len(rows) + 1  # header row included
    assert rows[0]["title"][:10] in markup
    assert 'class="rs-num"' in markup
    assert history.render_table([]) == history.render_empty_history()


def test_history_table_escapes_untrusted_titles():
    markup = history.render_table(
        [
            {
                "id": 1,
                "title": "<script>alert(1)</script>",
                "word_count": 120,
                "flesch_reading_ease": 61.2,
                "created_at": "2026-01-01T00:00:00+00:00",
            }
        ]
    )
    assert "<script>" not in markup
    assert "&lt;script&gt;" in markup


def test_build_ui_creates_three_tabs():
    ui = layout.build_ui()
    labels = [
        block.label
        for block in ui.blocks.values()
        if isinstance(block, gr.Tab) and getattr(block, "label", None)
    ]
    assert {"Analyze", "Results", "History"} <= set(labels)
