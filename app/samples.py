"""Three bundled sample texts.

They ship inside the repository so the workspace demos well on a cold start and
so nobody needs an outbound network request to try the analyser.  The three sit
at deliberately different difficulty levels: legal prose, developer release
notes and a plain-language lesson plan.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    id: str
    title: str
    description: str
    text: str

    @property
    def preview(self) -> str:
        flat = " ".join(self.text.split())
        return flat[:110].rstrip() + "..."


PRIVACY_POLICY = """We collect information that you provide directly to us, including your name, email address, and any correspondence that you send to our support team regarding your account. We also automatically collect certain technical information when you interact with the service, such as the type of device you are using, the operating system and browser version, and the pages that you visit before and after arriving at our website. This information is used to maintain the security of the platform, to diagnose technical problems, and to improve the accessibility of the documentation that we publish. Where we rely on legitimate interests as the legal basis for processing, we conduct a balancing assessment to confirm that those interests are not overridden by your rights and freedoms. You may request a copy of the personal data that we hold about you, and you may ask us to correct any inaccuracies that you identify in that record. Retention periods are determined by the category of data involved and by the statutory obligations that apply to our industry."""

RELEASE_NOTES = """Version 2.4 focuses on the parts of the editor that people use every day, and it fixes several problems that were reported during the beta. The sidebar now remembers which section you collapsed, so the workspace looks the same when you come back a day later. Search is roughly three times faster on large documents because the index is built once instead of on every keystroke. We replaced the old export dialog with a single screen that shows the file size before you commit, which removes the most common support request we received last quarter. Syntax highlighting no longer breaks when a file mixes tabs and spaces, and the diff view scrolls in step with the editor. Under the hood the parser was rewritten to fail loudly instead of quietly dropping malformed lines, so you will now see a clear error where previously the output was simply truncated. Upgrade by pulling the latest tag and restarting the service; no migration is required."""

LESSON_PLAN = """This lesson introduces students to the water cycle. We start with a short video, and then the class builds a diagram together on the whiteboard. Each student gets a card with one stage on it: evaporation, condensation, precipitation, or collection. Students move around the room and put their cards in the right order, which gets everyone talking about what happens next. After that, we run a small experiment with a jar, warm water, and a lid. The water rises, the lid cools it, and drops form. Students write down what they see in their notebooks. We finish with a quick quiz and a two-minute discussion about why the same water has been on Earth for millions of years. The whole lesson takes about forty minutes. Most students finish the quiz in class, so there is no homework unless a student was absent."""

SAMPLES: tuple[Sample, ...] = (
    Sample(
        id="privacy-policy",
        title="Privacy policy",
        description="Dense legal prose - the kind of page that usually needs work.",
        text=PRIVACY_POLICY,
    ),
    Sample(
        id="release-notes",
        title="Release notes",
        description="A developer changelog: technical, but written for people.",
        text=RELEASE_NOTES,
    ),
    Sample(
        id="lesson-plan",
        title="Lesson plan",
        description="Plain classroom instructions aimed at a general audience.",
        text=LESSON_PLAN,
    ),
)

SAMPLES_BY_ID = {sample.id: sample for sample in SAMPLES}


def get_sample(sample_id: str) -> Sample | None:
    return SAMPLES_BY_ID.get(sample_id)


def as_dicts() -> list[dict]:
    return [
        {
            "id": sample.id,
            "title": sample.title,
            "description": sample.description,
            "preview": sample.preview,
            "text": sample.text,
        }
        for sample in SAMPLES
    ]
