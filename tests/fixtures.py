"""Small synthetic content, quiz and decks. No network, API key or template needed."""

import copy
from pathlib import Path

from pptx import Presentation
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.util import Inches, Pt

CONTENT = {
    "topic": "Tea",
    "intro": {"title": "Intro", "citations": [
        {"claim": "Green tea and black tea come from the same plant.", "source_id": "S1",
         "status": "verified"}]},
    "key_points": {"title": "Points", "citations": [
        {"claim": "Black tea is oxidized more than green tea.", "source_id": "S2",
         "status": "verified"},
        {"claim": "Most tea is grown at altitude.", "source_id": "S2",
         "status": "partially_verified"},
        {"claim": "Tea was invented on a Tuesday.", "source_id": "S1",
         "status": "unverified"}]},
    "sources": [{"id": "S1", "title": "Tea botany", "url": "https://example.org/botany"},
                {"id": "S2", "title": "Tea processing", "url": "https://example.org/processing"}],
}

QUIZ = [
    {"id": "Q1", "type": "multiple_choice", "question": "What do green and black tea share?",
     "options": ["The same plant", "The same color", "The same taste", "The same price"],
     "answer": "The same plant", "explanation": "Both come from one species.",
     "claim_id": "C1", "source_id": "S1"},
    {"id": "Q2", "type": "short_answer", "question": "How does black tea processing differ?",
     "options": [], "answer": "It is oxidized more", "explanation": "Oxidation darkens leaves.",
     "claim_id": "C2", "source_id": "S2"},
]


def content():
    return copy.deepcopy(CONTENT)


def quiz():
    return copy.deepcopy(QUIZ)


def good_slides():
    """A deck that follows every rule: 9 content slides and 2 quiz slides."""
    fact = "Green tea and black tea both come from the same plant species. [S1]"
    other = "Black tea is oxidized for longer than green tea during processing. [S2]"
    slides = [{"text": "Tea"}, {"text": "Overview"}]
    slides += [{"text": f"Topic {i}\n{fact if i % 2 else other}"} for i in range(1, 7)]
    for q in QUIZ:
        options = [f"{'ABCD'[i]}. {o}" for i, o in enumerate(q["options"])]
        slides.append({"text": "\n".join([q["question"], *options]),
                       "notes": f"{q['answer']}. {q['explanation']}"})
    slides.append({"text": "References\n" + "\n".join(
        f"[{s['id']}] {s['title']} - {s['url']}" for s in CONTENT["sources"])})
    return slides


def save_deck(slides, path):
    """One text box per slide. Optional keys: notes, font, fixed,
    box=(left, top, width, height). Boxes grow with their text unless fixed is set."""
    prs = Presentation()   # python-pptx's default 10 x 7.5 inch deck
    for spec in slides:
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        box = slide.shapes.add_textbox(*(Inches(v) for v in spec.get("box", (0.5, 0.5, 9, 6))))
        frame = box.text_frame
        frame.word_wrap = True
        if spec.get("fixed"):
            frame.auto_size = MSO_AUTO_SIZE.NONE
        for i, line in enumerate(spec["text"].split("\n")):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            run = p.add_run()
            run.text = line
            run.font.size = Pt(18)
            run.font.name = spec.get("font", "Arial")
        if spec.get("notes"):
            slide.notes_slide.notes_text_frame.text = spec["notes"]
    prs.save(path)
    return Path(path)
