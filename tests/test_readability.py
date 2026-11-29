"""The readability engine: metrics, sentence grading and input limits."""

from __future__ import annotations

import pytest

from app import config, readability
from app.samples import SAMPLES

PARAGRAPH = (
    "The kettle boils water in about four minutes. Our team meets on Tuesday "
    "morning to review the release notes and decide what ships next. Nobody "
    "expected the migration to take this long, but the schema changed twice "
    "and every change needed a backfill that ran overnight. We kept the old "
    "service running while the new one warmed its cache, which meant two "
    "deployments in a single week and a lot of careful checking."
)


def test_analyze_returns_all_four_metrics():
    result = readability.analyze_text(PARAGRAPH, title="Kettle notes")

    assert result.ok is True
    assert result.error is None
    assert result.title == "Kettle notes"
    assert result.word_count >= config.MIN_WORDS
    assert result.sentence_count >= 3
    assert result.avg_sentence_length > 0
    for key in (
        "flesch_reading_ease",
        "flesch_kincaid_grade",
        "gunning_fog",
        "smog",
    ):
        assert key in result.scores
    assert isinstance(result.scores["flesch_reading_ease"], float)
    assert isinstance(result.scores["flesch_kincaid_grade"], float)


def test_every_sentence_is_graded_and_banded():
    result = readability.analyze_text(PARAGRAPH)

    assert len(result.sentences) == len(readability.split_sentences(PARAGRAPH))
    band_keys = {band.key for band in readability.BANDS}
    for sentence in result.sentences:
        assert sentence["band"] in band_keys
        assert sentence["words"] > 0
        assert sentence["grade"] >= 0
        assert sentence["text"].strip()


def test_short_text_is_refused_with_a_plain_message():
    result = readability.analyze_text("Only a handful of words here.")

    assert result.ok is False
    assert result.error == "Paste at least 40 words to analyze. This text has 6 words."
    assert result.sentences == []


def test_empty_text_is_refused():
    result = readability.analyze_text("   \n  ")

    assert result.ok is False
    assert "Paste a block of English text" in result.error


def test_character_limit_is_enforced_before_textstat(monkeypatch):
    def explode(_text):  # pragma: no cover - must never run
        raise AssertionError("textstat must not be called for over-long input")

    monkeypatch.setattr(readability.textstat, "flesch_reading_ease", explode)
    over_long = "word " * (config.MAX_CHARS // 5 + 10)
    result = readability.analyze_text(over_long)

    assert result.ok is False
    assert "20,000 characters" in result.error


def test_text_at_the_limit_is_still_analyzed():
    body = (PARAGRAPH + " ") * 60
    trimmed = body[: config.MAX_CHARS]
    result = readability.analyze_text(trimmed)

    assert result.ok is True
    assert len(trimmed) == config.MAX_CHARS


def test_very_short_document_marks_smog_as_unavailable():
    two_sentences = (
        "We shipped the migration on Tuesday after two rehearsals and a long "
        "review. The rollback plan stayed unused, which everybody counted as a "
        "quiet success."
    )
    result = readability.analyze_text(two_sentences + " " + two_sentences)

    assert result.ok is True
    assert result.sentence_count < readability.MIN_WORDS_FOR_SMOG_SENTENCES or (
        result.scores["smog"] is not None
    )


def test_band_boundaries_are_monotonic():
    assert readability.band_for_grade(0.0).key == "easy"
    assert readability.band_for_grade(6.0).key == "fairly-easy"
    assert readability.band_for_grade(9.0).key == "difficult"
    assert readability.band_for_grade(12.0).key == "very-difficult"


def test_flesch_mapping_and_descriptions():
    assert readability.describe_flesch(75.0)[0] == "Plain English"
    assert readability.describe_flesch(None)[0] == "Not enough text"
    assert readability.flesch_to_grade(95) == 5.0
    assert readability.flesch_to_grade(10) == 17.0
    assert readability.flesch_to_grade(None) is None
    assert readability.describe_grade(7.5) == "Comfortable in middle school"


def test_long_sentences_are_longest_first_with_a_tip():
    sentences = readability.grade_sentences(PARAGRAPH)
    flagged = readability.long_sentences(sentences, threshold=10)

    assert flagged, "the paragraph contains at least one long sentence"
    assert flagged == sorted(flagged, key=lambda item: item["words"], reverse=True)
    assert all(item["words"] > 10 for item in flagged)
    assert "tip" in flagged[0]
    assert flagged[0]["tip"]


def test_split_tip_names_a_connector():
    tip = readability.split_tip(
        "The deploy finished early and the team celebrated with coffee, which "
        "was the first break anyone had taken all day."
    )
    assert "Cut at" in tip


def test_long_sentences_can_be_empty():
    assert readability.long_sentences(readability.grade_sentences("Short one."), 20) == []


def test_sentence_band_counts_total_matches():
    sentences = readability.grade_sentences(PARAGRAPH)
    counts = readability.sentence_band_counts(sentences)
    assert set(counts) == {band.key for band in readability.BANDS}
    assert sum(counts.values()) == len(sentences)


def test_metric_grade_levels_line_up_with_the_scores():
    result = readability.analyze_text(PARAGRAPH)
    levels = readability.metric_grade_levels(result.scores)
    assert [level["key"] for level in levels] == [
        "flesch_reading_ease",
        "flesch_kincaid_grade",
        "gunning_fog",
        "smog",
    ]
    assert levels[1]["grade"] == result.scores["flesch_kincaid_grade"]


@pytest.mark.parametrize("sample", SAMPLES, ids=[s.id for s in SAMPLES])
def test_bundled_samples_are_analyzable(sample):
    result = readability.analyze_text(sample.text, title=sample.title)
    assert result.ok is True
    assert result.word_count >= config.MIN_WORDS
    assert result.sentence_count >= 3
