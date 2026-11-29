"""The readability engine.

Every number comes from :mod:`textstat` - no hand rolled formulas.  The engine
also grades each sentence individually (with textstat's own sentence tokenizer)
so the highlighting view, the distribution chart and the long-sentence
suggestions are all derived from a single pass.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Callable

import textstat

from app import config

#: textstat splits sentences with this pattern; we mirror it so per-sentence
#: counts always add up to the document sentence count.
SENTENCE_PATTERN = re.compile(r"\b[^.!?]+[.!?]*", re.UNICODE)

MIN_SENTENCE_WORDS = 3
MIN_WORDS_FOR_SMOG_SENTENCES = 3


@dataclass(frozen=True)
class Band:
    """A difficulty band for one sentence."""

    key: str
    label: str
    range_label: str
    upper_grade: float


BANDS: tuple[Band, ...] = (
    Band("easy", "Easy", "Grade 5 and below", 6.0),
    Band("fairly-easy", "Fairly easy", "Grades 6-8", 9.0),
    Band("difficult", "Difficult", "Grades 9-11", 12.0),
    Band("very-difficult", "Very difficult", "Grade 12 and up", math.inf),
)

BAND_BY_KEY = {band.key: band for band in BANDS}
DIFFICULT_BANDS = frozenset({"difficult", "very-difficult"})

METRIC_LABELS = {
    "flesch_reading_ease": "Flesch Reading Ease",
    "flesch_kincaid_grade": "Flesch-Kincaid Grade",
    "gunning_fog": "Gunning Fog",
    "smog": "SMOG Index",
}

GRADE_METRICS = ("flesch_kincaid_grade", "gunning_fog", "smog")


@dataclass
class AnalysisResult:
    """Everything the UI needs to render one document."""

    ok: bool
    error: str | None = None
    title: str = ""
    text: str = ""
    word_count: int = 0
    sentence_count: int = 0
    avg_sentence_length: float = 0.0
    scores: dict[str, float | None] = field(default_factory=dict)
    sentences: list[dict] = field(default_factory=list)

    @property
    def readable_words(self) -> bool:
        return self.ok


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def validate_text(raw_text: str | None) -> tuple[str, str | None]:
    """Return ``(cleaned_text, error_message)``; the error blocks the run."""
    text = (raw_text or "").strip()
    if not text:
        return "", "Paste a block of English text to analyze."
    if len(text) > config.MAX_CHARS:
        return "", (
            f"That text is {len(text):,} characters. Readscore analyzes up to "
            f"{config.MAX_CHARS:,} characters at a time - trim it and try again."
        )
    words = textstat.lexicon_count(text)
    if words < config.MIN_WORDS:
        return "", (
            f"Paste at least {config.MIN_WORDS} words to analyze. This text has "
            f"{words} word{'s' if words != 1 else ''}."
        )
    return text, None


# --------------------------------------------------------------------------- #
# Sentence handling
# --------------------------------------------------------------------------- #
def split_sentences(text: str) -> list[str]:
    """Split text into sentences the same way textstat counts them."""
    sentences = []
    for raw in SENTENCE_PATTERN.findall(text):
        sentence = raw.strip()
        if sentence:
            sentences.append(sentence)
    return sentences


def band_for_grade(grade: float) -> Band:
    for band in BANDS:
        if grade < band.upper_grade:
            return band
    return BANDS[-1]


def _grade_sentence(sentence: str) -> tuple[int, float]:
    words = textstat.lexicon_count(sentence)
    if words < MIN_SENTENCE_WORDS:
        return words, 0.0
    grade = _safe_metric(textstat.flesch_kincaid_grade, sentence)
    if grade is None:
        return words, 0.0
    return words, round(max(grade, 0.0), 1)


def grade_sentences(text: str) -> list[dict]:
    """Grade every sentence: word count, Flesch-Kincaid grade and band."""
    graded = []
    for index, sentence in enumerate(split_sentences(text)):
        words, grade = _grade_sentence(sentence)
        band = band_for_grade(grade)
        graded.append(
            {
                "index": index,
                "text": sentence,
                "words": words,
                "grade": grade,
                "band": band.key,
            }
        )
    return graded


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def _safe_metric(metric: Callable[[str], float], text: str) -> float | None:
    try:
        value = metric(text)
    except (ZeroDivisionError, ValueError, TypeError):
        return None
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return round(number, 1)


def sentence_band_counts(sentences: list[dict]) -> dict[str, int]:
    counts = {band.key: 0 for band in BANDS}
    for sentence in sentences:
        key = sentence.get("band")
        if key in counts:
            counts[key] += 1
    return counts


def analyze_text(raw_text: str | None, title: str | None = None) -> AnalysisResult:
    """Score a document.  Invalid input returns ``ok=False`` with a message."""
    text, error = validate_text(raw_text)
    if error:
        return AnalysisResult(ok=False, error=error)

    word_count = textstat.lexicon_count(text)
    sentence_count = max(textstat.sentence_count(text), 1)
    sentences = grade_sentences(text)
    polysyllables = textstat.polysyllabcount(text)

    scores: dict[str, float | None] = {
        "flesch_reading_ease": _safe_metric(textstat.flesch_reading_ease, text),
        "flesch_kincaid_grade": _safe_metric(textstat.flesch_kincaid_grade, text),
        "gunning_fog": _safe_metric(textstat.gunning_fog, text),
    }
    # SMOG extrapolates from a 30-sentence sample; below three sentences (or
    # with no polysyllabic words) the number is meaningless, so we say so.
    if sentence_count < MIN_WORDS_FOR_SMOG_SENTENCES or polysyllables == 0:
        scores["smog"] = None
    else:
        scores["smog"] = _safe_metric(textstat.smog_index, text)

    return AnalysisResult(
        ok=True,
        title=title or derive_title(text),
        text=text,
        word_count=word_count,
        sentence_count=sentence_count,
        avg_sentence_length=round(word_count / sentence_count, 1),
        scores=scores,
        sentences=sentences,
    )


def derive_title(text: str, limit: int = 64) -> str:
    """Use the opening words of the document as its title."""
    first = split_sentences(text)
    candidate = first[0] if first else text
    candidate = " ".join(candidate.split())
    if len(candidate) <= limit:
        return candidate.rstrip(".!?") or "Untitled analysis"
    clipped = candidate[:limit].rsplit(" ", 1)[0]
    return f"{clipped}..."


# --------------------------------------------------------------------------- #
# Plain-English interpretation
# --------------------------------------------------------------------------- #
FLESCH_BANDS: tuple[tuple[float, str, str], ...] = (
    (90.0, "Very easy", "Understood by an average 11-year-old."),
    (80.0, "Easy", "Conversational English; a 6th grader follows it."),
    (70.0, "Plain English", "Comfortable for most adults - a good docs target."),
    (60.0, "Standard", "Slightly formal; roughly 8th-9th grade."),
    (50.0, "Fairly difficult", "High-school reading level; tighten long sentences."),
    (30.0, "Difficult", "College level; readers have to work for it."),
    (-math.inf, "Very difficult", "Best for specialists; expect readers to drop off."),
)


def describe_flesch(value: float | None) -> tuple[str, str]:
    if value is None:
        return "Not enough text", "Add at least one full sentence to score ease."
    for threshold, label, description in FLESCH_BANDS:
        if value >= threshold:
            return label, description
    return "Very difficult", "Best for specialists; expect readers to drop off."


def describe_grade(value: float | None) -> str:
    if value is None:
        return "Not enough text"
    if value <= 5:
        return "Read by a 10-year-old"
    if value <= 8:
        return "Comfortable in middle school"
    if value <= 12:
        return "High-school reading level"
    if value <= 16:
        return "College reading level"
    return "Graduate-level prose"


def flesch_to_grade(value: float | None) -> float | None:
    """Map Flesch Reading Ease onto a comparable grade equivalent for charts."""
    if value is None:
        return None
    if value >= 90:
        return 5.0
    if value >= 80:
        return 6.0
    if value >= 70:
        return 7.0
    if value >= 60:
        return 8.5
    if value >= 50:
        return 11.0
    if value >= 30:
        return 14.0
    return 17.0


def metric_grade_levels(scores: dict[str, float | None]) -> list[dict]:
    """Four metrics projected onto one shared grade axis, for the bar chart."""
    return [
        {
            "key": "flesch_reading_ease",
            "label": "Flesch ease",
            "grade": flesch_to_grade(scores.get("flesch_reading_ease")),
            "display": _format_metric(scores.get("flesch_reading_ease")),
        },
        {
            "key": "flesch_kincaid_grade",
            "label": "Flesch-Kincaid",
            "grade": scores.get("flesch_kincaid_grade"),
            "display": _format_metric(scores.get("flesch_kincaid_grade")),
        },
        {
            "key": "gunning_fog",
            "label": "Gunning Fog",
            "grade": scores.get("gunning_fog"),
            "display": _format_metric(scores.get("gunning_fog")),
        },
        {
            "key": "smog",
            "label": "SMOG",
            "grade": scores.get("smog"),
            "display": _format_metric(scores.get("smog")),
        },
    ]


def _format_metric(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1f}"


# --------------------------------------------------------------------------- #
# Long-sentence suggestions
# --------------------------------------------------------------------------- #
CONNECTOR_PATTERN = re.compile(
    r"(?:[;,]\s+)|(?:\s(?:and|but|so|because|which|that|while|although|whereas|"
    r"however|then|when|if|as|since|who)\s)",
    re.IGNORECASE,
)


def split_tip(sentence: str, limit: int = 6) -> str:
    """Name a concrete place to cut a long sentence."""
    words = sentence.split()
    if len(words) <= limit:
        return "Short enough already."
    matches = list(CONNECTOR_PATTERN.finditer(sentence))
    if not matches:
        middle = len(sentence) // 2
        return (
            "No natural break found - split it in two near the middle "
            f"(around word {len(words) // 2}) and repeat the subject."
        )
    target = len(sentence) / 2
    best = min(matches, key=lambda match: abs(match.start() - target))
    before = " ".join(sentence[: best.start()].split()[-limit:])
    after = " ".join(sentence[best.end() :].split()[:limit])
    connector = best.group(0).strip() or "the break"
    return (
        f"Cut at \"{connector}\": end the sentence after \"...{before}\" and start a "
        f"new one at \"{after}...\"."
    )


def long_sentences(sentences: list[dict], threshold: int) -> list[dict]:
    """Sentences above the word threshold, longest first, each with a tip."""
    selected = [dict(item) for item in sentences if item.get("words", 0) > threshold]
    selected.sort(key=lambda item: item.get("words", 0), reverse=True)
    for item in selected:
        item["tip"] = split_tip(item.get("text", ""))
    return selected
