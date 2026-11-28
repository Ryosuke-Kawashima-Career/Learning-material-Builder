"""Learning Material Builder: topic -> research -> fact-check -> editable .pptx.

    uv run build_deck.py --topic "Intro to RAG"          # live (Gemini + Google Search)
    uv run build_deck.py --topic "Intro to RAG" --mock   # sample_content.json, no API calls
"""

import argparse
import copy
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

import httpx
from dotenv import load_dotenv
from pptx import Presentation

ROOT = Path(__file__).parent
TEMPLATE = ROOT / "templates" / "lecture_slides_template.pptx"
SAMPLE = ROOT / "sample_content.json"
DEFAULT_MODEL = "gemini-3.5-flash"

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


# ------------------------------------------------- research + fact-check (Gemini)

RESEARCH_PROMPT = """Search the web and write research notes for a university
lecture on: "{topic}".

Find the key concepts, how it works, why it matters, a useful comparison with an
alternative, and recent developments. Prefer PRIMARY sources: original papers
(arXiv, ACL, NeurIPS, journals), official documentation, standards/RFCs and vendor
specifications. Use blogs or news only when no primary source exists.

Write about 600 words of notes. After each fact, name its source (title and URL).
"""

SLIDES_PROMPT = """Turn these research notes on "{topic}" into lecture slide content.

Research notes:
{notes}

Pages found by Google Search while researching (real URLs; prefer these):
{pages}

Return ONLY a JSON object (no markdown fences) with EXACTLY the keys and list
lengths of this skeleton. Replace every <...> placeholder with real content.

{example}

Text length limits (the slide boxes are small; "\\n" starts a new line):
{limits}

Rules:
- "topic" must be "{topic}". Lists must have exactly the skeleton's number of items.
- Do not number points or bullets yourself; the template already shows numbers.
- Every section has "citations": the factual claims that section relies on, each
  with "source_id" pointing to an entry in "sources" and "status": "unchecked".
- "sources": every source you cite, with its real, exact URL taken from the notes or
  the page list (never invent URLs), and "primary": true/false.
- Use only facts from the research notes.
"""

SHORTEN_PROMPT = """These lecture slide texts are too long for their text boxes.
Rewrite each one to fit its limit, keeping the meaning. "\\n" starts a new line.

{items}

Return ONLY a JSON object (no markdown fences) mapping each field to its new text:
{{"<field>": "<new text>", ...}}
"""

# Max characters per line and max lines for each text field ("[]" = every list item).
# Found by rendering decks: longer text overflows the template's boxes.
LIMITS = {
    "title": (10, 2),
    "subtitle": (60, 1),
    "intro.title": (16, 2),
    "intro.subtitle": (30, 1),
    "intro.body": (320, 1),
    "key_points.title": (11, 2),
    "key_points.points[]": (130, 1),
    "details.title": (12, 2),
    "details.bullets[]": (110, 1),
    "details.callout_title": (26, 1),
    "details.callout": (120, 1),
    "why_it_matters.title": (10, 2),
    "why_it_matters.body": (340, 1),
    "comparison.title": (24, 1),
    "comparison.left_title": (14, 1),
    "comparison.right_title": (14, 1),
    "comparison.left": (150, 1),
    "comparison.right": (150, 1),
    "summary.points[]": (70, 1),
}

FACT_CHECK_PROMPT ="""You are a strict fact-checker for lecture material on "{topic}".

For each claim below, use Google Search to check it against primary sources.
The cited source is given; check that the claim is correct AND that the cited
source supports it.

Claims:
{claims}

Return ONLY a JSON object (no markdown fences):
{{"results": [{{"id": <claim id>, "status": "verified" | "partially_verified" | "unverified",
  "note": "<one short sentence: why, or what is wrong>"}}]}}
"""


def gemini_client():
    load_dotenv(ROOT / ".env")
    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("GEMINI_API_KEY is not set. Add it to .env (see README).")
    from google import genai
    return genai.Client()


def ask(client, model, prompt, search=False, as_json=False):
    """One Gemini call. Returns (text or parsed JSON, grounding pages)."""
    from google.genai import types
    config = types.GenerateContentConfig(temperature=0.2)
    if search:
        config.tools = [types.Tool(google_search=types.GoogleSearch())]
    last_error = None
    for _ in range(3):  # the model sometimes returns broken JSON; retry
        resp = client.models.generate_content(model=model, contents=prompt, config=config)
        meta = resp.candidates[0].grounding_metadata
        chunks = (meta.grounding_chunks or []) if meta else []
        pages = [{"title": c.web.title, "url": c.web.uri} for c in chunks if c.web]
        text = resp.text or ""
        if not as_json:
            return text, pages
        m = re.search(r"\{.*\}", text, re.S)
        try:
            if m:
                return json.loads(m.group(0)), pages
        except json.JSONDecodeError as e:
            last_error = e
    raise RuntimeError(f"Gemini did not return valid JSON: {last_error}")


def check_shape(content):
    """Make sure Gemini's JSON has what the template needs."""
    example = json.loads(SAMPLE.read_text(encoding="utf-8"))
    for key, value in example.items():
        if key not in content:
            raise ValueError(f"missing key {key!r}")
        if isinstance(value, dict):
            for sub, v in value.items():
                if sub not in content[key]:
                    raise ValueError(f"missing key {key}.{sub}")
                if isinstance(v, list) and sub != "citations" and len(content[key][sub]) != len(v):
                    raise ValueError(f"{key}.{sub} needs {len(v)} items")


def limits_text():
    return "\n".join(
        f"- {path}: max {n} characters" + (f" per line, max {lines} lines" if lines > 1 else "")
        for path, (n, lines) in LIMITS.items())


def text_fields(content):
    """Yield (field path, text) for every limited field, list items as path[i]."""
    for path in LIMITS:
        parts = path.removesuffix("[]").split(".")
        value = content
        for p in parts:
            value = value[p]
        if path.endswith("[]"):
            for i, item in enumerate(value):
                yield f"{path[:-2]}[{i}]", item, LIMITS[path]
        else:
            yield path, value, LIMITS[path]


def set_field(content, field, text):
    m = re.fullmatch(r"(.+)\[(\d+)\]", field)
    parts = (m.group(1) if m else field).split(".")
    target = content
    for p in parts[:-1]:
        target = target[p]
    if m:
        target[parts[-1]][int(m.group(2))] = text
    else:
        target[parts[-1]] = text


def too_long(content):
    bad = []
    for field, text, (n, lines) in text_fields(content):
        rows = str(text).split("\n")
        if len(rows) > lines or any(len(r) > n for r in rows):
            bad.append((field, text, n, lines))
    return bad


def shorten(client, model, content):
    """Ask Gemini to rewrite only the fields that break LIMITS (up to 2 rounds)."""
    for _ in range(2):
        bad = too_long(content)
        if not bad:
            return
        print(f"      shortening {len(bad)} text(s) that are too long ...")
        items = "\n".join(
            f'- {f} (max {n} chars per line, max {lines} line(s)): {json.dumps(t)}'
            for f, t, n, lines in bad)
        fixes, _ = ask(client, model, SHORTEN_PROMPT.format(items=items), as_json=True)
        for field, text in fixes.items():
            try:
                set_field(content, field, text)
            except (KeyError, IndexError, TypeError):
                pass
    for f, t, n, lines in too_long(content):
        print(f"      warning: {f} may still overflow: {t!r}")


def http_get(url, follow=True):
    headers = {"User-Agent": "Mozilla/5.0 (learning-material-builder)"}
    return httpx.get(url, headers=headers, follow_redirects=follow, timeout=15)


def resolve_redirect(url):
    """Grounding URLs are Google redirect links; return the real target URL."""
    try:
        r = http_get(url, follow=False)
        return r.headers.get("location", url)
    except httpx.HTTPError:
        return url


def url_status(url):
    """'ok', 'blocked' (exists but refuses bots) or 'broken'."""
    try:
        code = http_get(url).status_code
    except httpx.HTTPError:
        return "broken"
    if code < 400:
        return "ok"
    return "broken" if code in (404, 410) else "blocked"


def skeleton(value, key=""):
    """sample_content.json with every text replaced by a placeholder."""
    if isinstance(value, dict):
        return {k: skeleton(v, k) for k, v in value.items()}
    if isinstance(value, list):
        items = value[:1] if key in ("citations", "sources") else value
        return [skeleton(v, key) for v in items]
    if isinstance(value, bool):
        return value
    if key == "status":
        return "unchecked"
    if key == "id" or key == "source_id":
        return "S1"
    return f"<{key or 'text'}>"


def research(topic, model):
    client = gemini_client()
    example = json.dumps(skeleton(json.loads(SAMPLE.read_text(encoding="utf-8"))), indent=1)

    print(f"[1/4] Researching '{topic}' with {model} + Google Search ...")
    for _ in range(3):  # Gemini sometimes answers without searching; retry
        notes, pages = ask(client, model, RESEARCH_PROMPT.format(topic=topic), search=True)
        if pages:
            break
        print("      no search results, retrying ...")
    else:
        print("      warning: Gemini did not search; sources come from its own notes")
    pages =[{"title": p["title"], "url": resolve_redirect(p["url"])} for p in pages]
    print(f"      {len(pages)} pages found")

    print("[2/4] Writing slide content ...")
    page_list = "\n".join(f"- {p['title']}: {p['url']}" for p in pages) or "(none)"
    prompt = SLIDES_PROMPT.format(topic=topic, notes=notes, pages=page_list,
                                  example=example, limits=limits_text())
    for _ in range(2):
        content, _ = ask(client, model, prompt, as_json=True)
        try:
            check_shape(content)
            break
        except ValueError as e:
            print(f"      bad structure ({e}), retrying ...")
    else:
        sys.exit("Gemini kept returning the wrong structure.")
    # Fixed labels: these boxes are tiny, so the model doesn't write them.
    content.update(topic=topic, presenter="Prepared by: Course Instructor",
                   organization="Lecture Series", date=str(date.today().year))
    content["summary"]["title"] = "Summary"
    content["closing"]["title"] = "Q&A"
    shorten(client, model, content)
    content["research_notes"] = notes
    content["search_results"] = pages

    print(f"[3/4] Checking {len(content['sources'])} source URLs ...")
    for src in content["sources"]:
        src["url_status"] = url_status(src["url"])

    claims, refs = [], []
    sources = {s["id"]: s for s in content["sources"]}
    for key in DECK:
        for c in content.get(key, {}).get("citations", []) if key in content else []:
            src = sources.get(c.get("source_id"))
            cite = f"{src['title']} <{src['url']}>" if src else "no source"
            claims.append(f'{len(claims)}. "{c["claim"]}" -- cited source: {cite}')
            refs.append(c)

    print(f"[4/4] Fact-checking {len(claims)} claims with Google Search ...")
    result, _ = ask(client, model, FACT_CHECK_PROMPT.format(
        topic=topic, claims="\n".join(claims)), search=True, as_json=True)
    for r in result.get("results", []):
        i = int(r.get("id", -1))
        if 0 <= i < len(refs):
            refs[i]["status"] = r.get("status", "unverified")
            refs[i]["note"] = r.get("note", "")
    for c in refs:
        src = sources.get(c.get("source_id"))
        if c.get("status") not in ("verified", "partially_verified"):
            c["status"] = "unverified"
        if src is None or src["url_status"] == "broken":
            c["status"] = "unverified"
            c["note"] = (c.get("note", "") + " Cited URL is missing or broken.").strip()
    return content


# --------------------------------------------------------------- deck builder

def notes_for(section, sources):
    """Speaker notes: each claim with its fact-check status and source."""
    lines = ["Sources / fact-check:"]
    for c in section.get("citations", []):
        src = sources.get(c.get("source_id"))
        tag = "" if c["status"] == "verified" else "[CHECK] "
        where = f"{src['title']} - {src['url']}" if src else "no source found"
        note = f" Note: {c['note']}" if c.get("note") else ""
        lines.append(f"- {tag}{c['claim']} ({c['status']}) <{where}>{note}")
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
    lines += ["## Sources", "", "| ID | Title | Primary | URL | URL check |",
              "| :--- | :--- | :--- | :--- | :--- |"]
    for x in content["sources"]:
        lines.append(f"| {x['id']} | {x['title']} | {'yes' if x.get('primary') else 'no'} "
                     f"| {x['url']} | {x.get('url_status', '-')} |")
    lines += ["", "## Claims", "", "| Slide | Claim | Status | Source | Note |",
              "| :--- | :--- | :--- | :--- | :--- |"]
    for key in DECK:
        for c in content.get(key, {}).get("citations", []) if key in content else []:
            status = c["status"] if c["status"] == "verified" else f"**{c['status']}**"
            lines.append(f"| {key} | {c['claim']} | {status} | {c.get('source_id') or '-'} "
                         f"| {c.get('note', '')} |")
    if content.get("search_results"):
        lines += ["", "## Pages found by Google Search during research", ""]
        lines += [f"- {g['title']}: {g['url']}" for g in content["search_results"]]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "deck"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--topic", required=True, help="Lecture topic")
    ap.add_argument("--mock", action="store_true", help="Use sample_content.json, no API calls")
    ap.add_argument("--out", help="Output folder (default: outputs/<topic>)")
    ap.add_argument("--model", default=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL),
                    help=f"Gemini model (default: {DEFAULT_MODEL})")
    args = ap.parse_args()

    out_dir = Path(args.out) if args.out else ROOT / "outputs" / slugify(args.topic)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.mock:
        content = json.loads(SAMPLE.read_text(encoding="utf-8"))
        if args.topic.lower() != content["topic"].lower():
            print(f"Note: --mock always uses the sample topic '{content['topic']}'.")
    else:
        content = research(args.topic, args.model)
        (out_dir / "content.json").write_text(
            json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")

    build_pptx(content, out_dir / "deck.pptx")
    write_sources_md(content, out_dir / "sources.md", mock=args.mock)
    print(f"Wrote {out_dir / 'deck.pptx'}")
    print(f"Wrote {out_dir / 'sources.md'}")


if __name__ == "__main__":
    main()
