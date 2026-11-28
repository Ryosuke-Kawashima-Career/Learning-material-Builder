"""Learning Material Builder: topic -> research -> fact-check -> editable .pptx.

Step 1 (mockup): only --mock is implemented. It fills the template with
sample_content.json and makes no API calls.

    uv run build_deck.py --topic "Intro to RAG" --mock
"""

import argparse
import copy
import json
import re
import sys
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).parent
TEMPLATE = ROOT / "templates" / "lecture_slides_template.pptx"
SAMPLE = ROOT / "sample_content.json"

# Template slides (1-based) used by the fixed deck, in output order.
# Every other template slide is deleted.
DECK = {
    "cover": 1,
    "agenda": 2,
    "intro": 4,
    "key_points": 5,
    "details": 6,
    "why_it_matters": 7,
    "comparison": 9,
    "summary": 13,
    "closing": 14,
}

# Agenda slide: (number box, label box) pairs in reading order 01..10.
AGENDA_ROWS = [
    ("TextBox 23", "TextBox 3"), ("TextBox 27", "TextBox 6"),
    ("TextBox 25", "TextBox 4"), ("TextBox 29", "TextBox 9"),
    ("TextBox 31", "TextBox 7"), ("TextBox 24", "TextBox 5"),
    ("TextBox 28", "TextBox 8"), ("TextBox 26", "TextBox 10"),
    ("TextBox 30", "TextBox 11"), ("TextBox 32", "TextBox 12"),
]


# ---------------------------------------------------------------- pptx helpers

def find(slide, name):
    """Find a shape by name, searching inside groups too."""
    def walk(shapes):
        for sh in shapes:
            if sh.name == name:
                return sh
            if sh.shape_type == 6:  # group
                hit = walk(sh.shapes)
                if hit is not None:
                    return hit
        return None

    shape = walk(slide.shapes)
    if shape is None:
        raise KeyError(f"shape {name!r} not found on slide")
    return shape


def set_text(shape, text):
    """Replace a shape's text but keep the style of its first run.

    Each line of `text` becomes one paragraph. Extra runs (Canva exports often
    split text into many runs) and extra paragraphs are removed.
    """
    tf = shape.text_frame
    lines = str(text).split("\n")
    paras = list(tf.paragraphs)
    # Add paragraphs if needed by copying the last one.
    while len(paras) < len(lines):
        new_p = copy.deepcopy(paras[-1]._p)
        paras[-1]._p.addnext(new_p)
        paras = list(tf.paragraphs)
    # Remove surplus paragraphs.
    for p in paras[len(lines):]:
        p._p.getparent().remove(p._p)
    for p, line in zip(tf.paragraphs, lines):
        runs = p.runs
        if not runs:
            p.add_run().text = line
            continue
        runs[0].text = line
        for r in runs[1:]:
            r._r.getparent().remove(r._r)


def fill(slide, mapping):
    for name, text in mapping.items():
        set_text(find(slide, name), text)


def delete_shape(slide, name):
    sh = find(slide, name)
    sh._element.getparent().remove(sh._element)


def set_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def keep_only(prs, keep_indices):
    """Keep the given 0-based slides, in the given order; delete the rest."""
    sld_ids = prs.slides._sldIdLst
    items = list(sld_ids)
    for i, sld in enumerate(items):
        if i not in keep_indices:
            prs.part.drop_rel(sld.rId)
            sld_ids.remove(sld)
    by_index = {i: items[i] for i in keep_indices}
    for sld in list(sld_ids):
        sld_ids.remove(sld)
    for i in keep_indices:
        sld_ids.append(by_index[i])


# --------------------------------------------------------------- deck builder

def notes_for(section, sources):
    """Speaker notes: each claim with its fact-check status and source."""
    lines = ["Sources / fact-check:"]
    for c in section.get("citations", []):
        src = sources.get(c.get("source_id"))
        tag = "" if c["status"] == "verified" else "[CHECK] "
        where = f"{src['title']} - {src['url']}" if src else "no source found"
        lines.append(f"- {tag}{c['claim']} ({c['status']}) <{where}>")
    return "\n".join(lines)


def build_pptx(content, out_path):
    prs = Presentation(TEMPLATE)
    slides = prs.slides
    s = lambda key: slides[DECK[key] - 1]
    sources = {src["id"]: src for src in content["sources"]}

    # Cover
    fill(s("cover"), {
        "TextBox 2": content["title"],
        "TextBox 29": content["presenter"],
        "TextBox 30": content["organization"],
        "TextBox 31": content["date"],
        "TextBox 32": content["subtitle"],
    })

    # Agenda: titles of the content slides
    agenda = [content[k]["title"].replace("\n", " ") for k in
              ("intro", "key_points", "details", "why_it_matters",
               "comparison", "summary", "closing")]
    fill(s("agenda"), {"TextBox 2": "Agenda"})
    for i, (num_box, label_box) in enumerate(AGENDA_ROWS):
        if i < len(agenda):
            set_text(find(s("agenda"), label_box), agenda[i])
        else:
            delete_shape(s("agenda"), num_box)
            delete_shape(s("agenda"), label_box)

    c = content["intro"]
    fill(s("intro"), {"TextBox 5": c["title"], "TextBox 6": c["subtitle"],
                      "TextBox 4": c["body"]})

    c = content["key_points"]
    fill(s("key_points"), {"TextBox 10": c["title"]})
    for box, text in zip(["TextBox 6", "TextBox 8", "TextBox 7", "TextBox 9"], c["points"]):
        set_text(find(s("key_points"), box), text)

    c = content["details"]
    fill(s("details"), {"TextBox 23": c["title"], "TextBox 21": c["callout_title"],
                        "TextBox 22": c["callout"]})
    for box, text in zip(["TextBox 7", "TextBox 13", "TextBox 10", "TextBox 16", "TextBox 19"],
                         c["bullets"]):
        set_text(find(s("details"), box), text)

    c = content["why_it_matters"]
    fill(s("why_it_matters"), {"TextBox 4": c["title"], "TextBox 5": c["body"]})

    c = content["comparison"]
    fill(s("comparison"), {
        "TextBox 21": c["title"],
        "TextBox 17": c["left_title"], "TextBox 19": c["left"],
        "TextBox 18": c["right_title"], "TextBox 20": c["right"],
    })

    c = content["summary"]
    fill(s("summary"), {"TextBox 2": c["title"]})
    for box, text in zip(["TextBox 10", "TextBox 14", "TextBox 12"], c["points"]):
        set_text(find(s("summary"), box), text)

    fill(s("closing"), {
        "TextBox 2": content["closing"]["title"],
        "TextBox 3": content["presenter"],
        "TextBox 4": content["organization"],
        "TextBox 5": "Sources: see speaker notes and sources.md",
        "TextBox 6": content["date"],
        "TextBox 7": content["topic"],
    })

    # Speaker notes with citations
    for key in DECK:
        if key in content and "citations" in content[key]:
            set_notes(s(key), notes_for(content[key], sources))
    set_notes(s("closing"), "References:\n" + "\n".join(
        f"[{x['id']}] {x['title']} - {x['url']}" for x in content["sources"]))

    keep_only(prs, [n - 1 for n in DECK.values()])
    prs.save(out_path)


def write_sources_md(content, out_path, mock):
    lines = [f"# Sources and fact-check: {content['topic']}", ""]
    if mock:
        lines += ["> Mock run: content is hand-written sample data, not produced "
                  "by the research/fact-check pipeline.", ""]
    lines += ["## Sources", "", "| ID | Title | Primary | URL |", "| :--- | :--- | :--- | :--- |"]
    for x in content["sources"]:
        lines.append(f"| {x['id']} | {x['title']} | {'yes' if x['primary'] else 'no'} | {x['url']} |")
    lines += ["", "## Claims", "", "| Slide | Claim | Status | Source |",
              "| :--- | :--- | :--- | :--- |"]
    for key in DECK:
        for c in content.get(key, {}).get("citations", []) if key in content else []:
            status = c["status"] if c["status"] == "verified" else f"**{c['status']}**"
            lines.append(f"| {key} | {c['claim']} | {status} | {c.get('source_id') or '-'} |")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "deck"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--topic", required=True, help="Lecture topic")
    ap.add_argument("--mock", action="store_true", help="Use sample_content.json, no API calls")
    ap.add_argument("--out", help="Output folder (default: outputs/<topic>)")
    args = ap.parse_args()

    if not args.mock:
        sys.exit("Live research is not implemented yet (Step 2). Use --mock.")

    content = json.loads(SAMPLE.read_text(encoding="utf-8"))
    if args.topic.lower() != content["topic"].lower():
        print(f"Note: --mock always uses the sample topic '{content['topic']}'.")

    out_dir = Path(args.out) if args.out else ROOT / "outputs" / slugify(args.topic)
    out_dir.mkdir(parents=True, exist_ok=True)
    build_pptx(content, out_dir / "deck.pptx")
    write_sources_md(content, out_dir / "sources.md", mock=args.mock)
    print(f"Wrote {out_dir / 'deck.pptx'}")
    print(f"Wrote {out_dir / 'sources.md'}")


if __name__ == "__main__":
    main()
