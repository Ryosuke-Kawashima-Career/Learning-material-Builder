"""Offline evaluation of the deck review. No network, API key or AI tool.

    uv run python -m evals.run

Each case puts one known defect into a deck that follows every rule, and compares the
issue kinds the review reports with the expected ones. An extra kind is a false alarm,
a missing one is a miss; both fail. The Gemini content check is not evaluated here.
"""

import contextlib
import io
import tempfile
from pathlib import Path
from unittest import mock

import studio
from tests import fixtures

QUIZ_1, QUIZ_2, REFERENCES = 8, 9, 10   # positions in fixtures.good_slides()
LONG = "\n".join(["This line repeats to fill far more room than its box has. [S1]"] * 8)


def replace(index, old, new, key="text"):
    def change(slides):
        if old not in slides[index][key]:
            raise ValueError(f"fixture no longer contains {old!r}")
        slides[index][key] = slides[index][key].replace(old, new)
    return change


def update(index, **values):
    return lambda slides: slides[index].update(values)


CASES = [   # name, change to the good deck, expected issue kinds
    ("clean deck", lambda s: None, []),
    ("fact without a source marker", replace(2, " [S1]", ""), ["no_citation"]),
    ("unknown source", replace(2, "[S1]", "[S9]"), ["references_incomplete", "unknown_source"]),
    ("incomplete references", replace(REFERENCES, "[S2]", ""), ["references_incomplete"]),
    ("untitled references", replace(REFERENCES, "References", "Links"), ["no_references"]),
    ("missing question", lambda s: s.pop(QUIZ_2), ["quiz_missing"]),
    ("reworded question", replace(QUIZ_1, "do green and black tea share", "is shared by "
                                  "green and black tea"), ["quiz_reworded"]),
    ("changed option", replace(QUIZ_1, "The same price", "Equal cost"), ["quiz_options_changed"]),
    ("answer on the slide", replace(QUIZ_2, "differ?", "differ?\nIt is oxidized more"),
     ["quiz_answer_shown"]),
    ("correct option marked", replace(QUIZ_1, "The same plant", "The same plant (correct)"),
     ["quiz_answer_shown"]),
    ("answer not in the notes", update(QUIZ_2, notes="See the book."),
     ["quiz_answer_not_in_notes"]),
    ("too few slides", lambda s: s.__delitem__(slice(3, 5)), ["slide_count"]),
    ("too many fonts", lambda s: [s[i].update(font=f) for i, f in ((1, "Lato"), (2, "Georgia"))],
     ["fonts"]),
    ("text too long for a fixed box", update(3, text=LONG, box=(0.5, 0.5, 9, 1), fixed=True),
     ["overflow"]),
    ("growing box with room to grow", update(3, text=LONG, box=(0.5, 0.5, 9, 1)), []),
    ("growing box runs off the slide", update(3, text=LONG, box=(0.5, 6, 9, 1)), ["overflow"]),
    ("text off the slide", update(1, box=(9.5, 0.5, 3, 1), text="Overview of the topic"),
     ["off_slide"]),
    ("placeholder text", update(1, text="Click to add title"), ["placeholder"]),
    ("empty text box", update(1, text=""), ["empty_box"]),
]


def review_cases(folder):
    failures = []
    for name, change, expected in CASES:
        slides = fixtures.good_slides()
        change(slides)
        deck = fixtures.save_deck(slides, folder / "deck.pptx")
        issues = studio.review(deck, fixtures.content(), fixtures.quiz())
        actual = sorted({i["kind"] for i in issues})
        if actual != sorted(expected):
            failures.append(f"{name}: expected {sorted(expected)}, got {actual}")
    return failures


def mock_build(folder):
    """The full mock command: 11 high issues, then 5 after feedback, so round 2 is final."""
    argv = ["studio.py", "--topic", "Intro to RAG", "--mock", "--generator", "mock",
            "--out", str(folder / "out")]
    with mock.patch("sys.argv", argv), contextlib.redirect_stdout(io.StringIO()):
        studio.main()
    report = (folder / "out" / "final" / "report.md").read_text(encoding="utf-8")
    wanted = ["| 1 | issues | 11 |", "| 2 | issues | 5 |", "Final deck: round 2 "]
    return [f"mock build: report.md lacks {w!r}" for w in wanted if w not in report]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        failures = review_cases(Path(tmp))
        if studio.v1.TEMPLATE.exists():
            failures += mock_build(Path(tmp))
            print("mock build checked")
        else:
            print("SKIPPED mock build: the slide template is not in git (see README)")
    if failures:
        raise SystemExit("\n".join(failures))
    print(f"{len(CASES)} deck review cases passed")


if __name__ == "__main__":
    main()
