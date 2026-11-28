"""Learning Material Studio: verified content + quiz -> external slide generator -> review -> feedback.

    uv run studio.py --topic "Intro to RAG" --mock --generator mock   # no API calls, no CLI
    uv run studio.py --topic "Intro to RAG" --mock --generator claude --rounds 2

This app owns the content (facts, sources, quiz). An external LLM CLI writes the
deck. This app reviews the deck and sends feedback for a few rounds.
See dev/plans/source_content_implementation_plan.md.
"""

import argparse
import difflib
import json
import math
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from pptx import Presentation
from pptx.util import Pt

import build_deck as v1

ROOT = v1.ROOT
SAMPLE_QUIZ = ROOT / "sample_quiz.json"
SLIDES_MIN, SLIDES_MAX = 8, 12   # content slides, not counting quiz slides

# ----------------------------------------------------------------- content pack

def claims_of(content):
    """All claims in slide order, with ids C1, C2, ..."""
    out = []
    for key in v1.DECK:
        for c in content.get(key, {}).get("citations", []) if key in content else []:
            out.append({"id": f"C{len(out) + 1}", "section": key, **c})
    return out


def usable_claims(content):
    return [c for c in claims_of(content)
            if c["status"] in ("verified", "partially_verified") and c.get("source_id")]


def check_quiz(quiz, content):
    """Plain-code checks from plan step 1b. Returns a list of problems."""
    claims = {c["id"]: c for c in claims_of(content)}
    sources = {s["id"] for s in content["sources"]}
    problems, used = [], set()
    for q in quiz:
        qid = q.get("id", "?")
        c = claims.get(q.get("claim_id"))
        if c is None:
            problems.append(f"{qid}: claim {q.get('claim_id')} does not exist")
        elif c["status"] != "verified":
            problems.append(f"{qid}: claim {c['id']} is {c['status']}, not verified")
        if q.get("source_id") not in sources:
            problems.append(f"{qid}: source {q.get('source_id')} is not in the source list")
        if q["type"] == "multiple_choice":
            opts = q.get("options", [])
            if len(opts) != 4 or len(set(opts)) != 4:
                problems.append(f"{qid}: needs exactly 4 different options")
            if q.get("answer") not in opts:
                problems.append(f"{qid}: answer is not one of the options")
        if q.get("claim_id") in used:
            problems.append(f"{qid}: claim {q.get('claim_id')} is used by another question")
        used.add(q.get("claim_id"))
    return problems


def write_brief(content, quiz, path):
    sources = {s["id"]: s for s in content["sources"]}
    lines = [f"# Lecture brief: {content['topic']}", "",
             "Audience: university students meeting the topic for the first time.", "",
             "## Facts (use only these)", ""]
    for c in usable_claims(content):
        lines.append(f"- {c['id']}: {c['claim']} [{c['source_id']}]")
    lines += ["", "## Sources", ""]
    lines += [f"- [{s['id']}] {s['title']} - {s['url']}" for s in sources.values()]
    lines += ["", "## Quiz (copy word for word, do not change)", ""]
    for i, q in enumerate(quiz, 1):
        lines.append(f"### {q['id']} ({q['type'].replace('_', ' ')})")
        lines.append(f"Question: {q['question']}")
        for j, o in enumerate(q.get("options", [])):
            lines.append(f"  {'ABCD'[j]}. {o}")
        lines.append(f"Answer (speaker notes only): {q['answer']}")
        lines.append(f"Explanation (speaker notes only): {q['explanation']} [{q['source_id']}]")
        lines.append("")
    lines += ["## Rules", "",
              "- Use only the facts above. Do not add facts from your own knowledge.",
              "- Put the source marker, e.g. [S1], right after each fact on the slide.",
              f"- {SLIDES_MIN}-{SLIDES_MAX} content slides, then one slide per quiz question, "
              "then a final slide titled \"References\" listing every source as [S#] title - URL.",
              "- Quiz slides show the question (and options) only. Answers and explanations go "
              "in the speaker notes, never on the slide.",
              "- Base the design on template.pptx in this folder. Keep text inside its boxes "
              "and on the slide. Use at most 2 font families.",
              "- Output: an editable deck.pptx in this folder."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_quiz_md(quiz, sources, path, flagged=()):
    lines = ["# Check your understanding", ""]
    for i, q in enumerate(quiz, 1):
        lines.append(f"**{i}. {q['question']}**")
        lines += [f"   - {'ABCD'[j]}. {o}" for j, o in enumerate(q.get("options", []))]
        if not q.get("options"):
            lines.append("   - Your answer: ____________________")
        lines.append("")
    lines += ["---", "", "## Answer key", ""]
    for i, q in enumerate(quiz, 1):
        src = sources.get(q["source_id"], {})
        tag = "[CHECK] " if q["id"] in flagged else ""
        lines.append(f"{i}. {tag}**{q['answer']}**. {q['explanation']} "
                     f"Source: [{q['source_id']}] {src.get('title', '?')} - {src.get('url', '?')}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------- Gemini: quiz + content check

QUIZ_PROMPT = """Write a follow-up quiz for students after a lecture on "{topic}".

Use ONLY these verified facts. Each question tests exactly one fact; do not use a fact
twice. Test understanding of an important idea, not trivia such as author names.

Facts:
{facts}

Write {n} questions: {n_mc} multiple choice and {n_sa} short answer.
- multiple choice: exactly 4 different options, exactly one of them correct; the wrong
  options must be clearly wrong according to the facts. "answer" is the correct option,
  copied exactly.
- short answer: "options" is []; "answer" is a short model answer.
- "explanation": one sentence saying why, based on the fact.
- "claim_id" and "source_id": the fact's ids, exactly as given.

Return ONLY a JSON object (no markdown fences):
{{"quiz": [{{"type": "multiple_choice" | "short_answer", "question": "...", "options": [...],
  "answer": "...", "explanation": "...", "claim_id": "C1", "source_id": "S1"}}]}}
"""

CONTENT_CHECK_PROMPT = """You check lecture slides on "{topic}" against a list of verified facts.

Verified facts (the ONLY allowed source of factual content):
{facts}

Slides (number: text):
{slides}

Quiz (answers are not on the slides):
{quiz}

1. For every FACTUAL statement on the slides, give a verdict:
   - "supported": it says the same as one of the facts (paraphrase, shortening or a fair
     summary of several facts is fine),
   - "unsupported": it states something not found in the facts,
   - "contradicts": it conflicts with a fact.
   Skip titles, section labels, navigation, numbering, footers, quiz slides, the References
   slide and non-factual phrases (e.g. "Today we look at..."). Diagrams labels count only
   if they make a factual claim.
2. For each quiz question: does the answer follow from its fact ("answer_ok"), and could
   another option or answer also be judged correct ("ambiguous")?
3. List ids of important facts that no slide covers.

Return ONLY a JSON object (no markdown fences):
{{"statements": [{{"slide": 3, "text": "...", "verdict": "supported" | "unsupported" | "contradicts",
   "claim_id": "C1" or null, "note": "short reason"}}],
  "quiz": [{{"id": "Q1", "answer_ok": true, "ambiguous": false, "note": "short reason"}}],
  "uncovered": ["C4"]}}
"""

N_QUIZ, N_MC = 5, 3


def facts_text(claims):
    return "\n".join(f"- {c['id']} [{c['source_id']}]: {c['claim']}" for c in claims)


def make_quiz(client, model, content):
    """Plan step 1b: one Gemini call, code checks, one retry for questions that fail."""
    verified = [c for c in claims_of(content) if c["status"] == "verified" and c.get("source_id")]
    n = min(N_QUIZ, len(verified))
    if n == 0:
        print("      warning: no verified claims, so no quiz")
        return []
    n_mc = min(N_MC, n)
    quiz, used = [], set()
    for attempt in range(2):
        missing = n - len(quiz)
        if missing <= 0:
            break
        free = [c for c in verified if c["id"] not in used]
        need_mc = max(0, n_mc - sum(q["type"] == "multiple_choice" for q in quiz))
        need_mc = min(need_mc, missing)
        prompt = QUIZ_PROMPT.format(topic=content["topic"], facts=facts_text(free), n=missing,
                                    n_mc=need_mc, n_sa=missing - need_mc)
        result, _ = v1.ask(client, model, prompt, as_json=True)
        for q in result.get("quiz", [])[:missing]:
            q.setdefault("options", [])
            q["id"] = f"Q{len(quiz) + 1}"
            problems = check_quiz(quiz + [q], content)
            if problems:
                print(f"      dropped a question: {problems[-1]}")
                continue
            quiz.append(q)
            used.add(q["claim_id"])
    for i, q in enumerate(quiz, 1):   # renumber after drops
        q["id"] = f"Q{i}"
    return quiz


def content_check(client, model, deck_path, content, quiz):
    """Plan step 3, Gemini part: are the slide statements backed by the verified facts?"""
    prs = Presentation(deck_path)
    slides = "\n".join(f"{n}: " + slide_info(s)["text"].replace("\n", " / ")
                       for n, s in enumerate(prs.slides, 1))
    quiz_txt = "\n".join(f"- {q['id']} (fact {q['claim_id']}): {q['question']} "
                         f"Options: {q.get('options') or '-'} Answer: {q['answer']}" for q in quiz)
    prompt = CONTENT_CHECK_PROMPT.format(topic=content["topic"], facts=facts_text(
        usable_claims(content)), slides=slides, quiz=quiz_txt or "(none)")
    result, _ = v1.ask(client, model, prompt, as_json=True)
    issues = []
    for st in result.get("statements", []):
        verdict = st.get("verdict")
        if verdict in ("unsupported", "contradicts"):
            what = "is not in the verified facts" if verdict == "unsupported" else \
                "contradicts the verified facts"
            issues.append({"slide": int(st.get("slide") or 0), "kind": verdict, "severity": "high",
                           "message": f'"{st.get("text", "")[:120]}" {what} '
                                      f'({st.get("note", "")}). Remove it or replace it with a '
                                      "fact from brief.md."})
    for r in result.get("quiz", []):
        if r.get("answer_ok") is False or r.get("ambiguous"):
            kind = "quiz_answer_wrong" if r.get("answer_ok") is False else "quiz_ambiguous"
            # severity "app": this app's own quiz is at fault, not the deck. Not sent as
            # feedback and doesn't block a round; flagged [CHECK] in quiz.md.
            issues.append({"slide": 0, "kind": kind, "severity": "app",
                           "message": f"{r.get('id')}: {r.get('note', '')}"})
    for cid in result.get("uncovered", []):
        claim = next((c for c in claims_of(content) if c["id"] == cid), None)
        if claim:
            issues.append({"slide": 0, "kind": "uncovered", "severity": "low",
                           "message": f"Fact {cid} is not on any slide: {claim['claim']} "
                                      f"[{claim['source_id']}]"})
    return issues


# ------------------------------------------------------------------- generators

PROMPT = ("Read brief.md{fb} in this folder. Write a python-pptx script make_deck.py that "
          "creates deck.pptx following every rule in the brief, and run it with: "
          "uv run --with python-pptx make_deck.py . Do not ask questions; finish when "
          "deck.pptx exists.")
PROMPT_FB = (" and feedback.md. previous.pptx is the last version; fix every issue listed in "
             "feedback.md and change nothing else")

GENERATORS = {   # claude + codex pass the Step 0 test; gemini is still blocked by sign-in
    # On Windows Claude runs commands through PowerShell, so a Bash(...) rule alone doesn't match.
    "claude": lambda p: ["claude", "-p", p, "--permission-mode", "acceptEdits",
                         "--allowedTools", "Bash(uv:*)", "PowerShell(uv:*)", "Bash(python:*)",
                         "PowerShell(python:*)", "Read", "Write", "Edit"],
    "gemini": lambda p: ["gemini", "-p", p, "--yolo"],
    "codex": lambda p: ["codex", "exec", "-s", "workspace-write", "--skip-git-repo-check", p],
    "mock": None,
}


def run_cli(name, folder, has_feedback, timeout=900):
    prompt = PROMPT.format(fb=PROMPT_FB if has_feedback else "")
    cmd = GENERATORS[name](prompt)
    exe = shutil.which(cmd[0])
    if exe is None:
        return f"{cmd[0]} not found on PATH"
    try:
        r = subprocess.run([exe, *cmd[1:]], cwd=folder, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           stdin=subprocess.DEVNULL)
        (folder / "generator.log").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr,
                                              encoding="utf-8")
        return None if r.returncode == 0 else f"{name} exited with code {r.returncode}"
    except subprocess.TimeoutExpired:
        return f"{name} timed out after {timeout} s"


def mock_generate(content, quiz, folder, has_feedback):
    """Stands in for an external CLI. Round 1: the v1 deck as is. With feedback, it also
    adds quiz slides and a References slide (but no [S#] markers), so the loop shows
    some issues fixed and some still open."""
    out = folder / "deck.pptx"
    v1.build_pptx(content, out)
    fb = (folder / "feedback.md").read_text(encoding="utf-8") if has_feedback else ""
    if not fb:
        return None
    prs = Presentation(out)
    blank = next((l for l in prs.slide_layouts if l.name.lower() == "blank"), prs.slide_layouts[-1])
    w, h = prs.slide_width, prs.slide_height

    def add_slide(title, body, notes=""):
        s = prs.slides.add_slide(blank)
        for text, top, height, size in ((title, 0.08, 0.15, 36), (body, 0.28, 0.62, 20)):
            tf = s.shapes.add_textbox(int(w * 0.08), int(h * top), int(w * 0.84),
                                      int(h * height)).text_frame
            tf.word_wrap = True
            for i, line in enumerate(text.split("\n")):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.text = line
                p.font.size = Pt(size)
        if notes:
            s.notes_slide.notes_text_frame.text = notes

    if "quiz" in fb.lower():
        for i, q in enumerate(quiz, 1):
            opts = "\n".join(f"{'ABCD'[j]}. {o}" for j, o in enumerate(q.get("options", [])))
            add_slide(f"Quiz {i}/{len(quiz)}", q["question"] + ("\n" + opts if opts else ""),
                      f"Answer: {q['answer']}\n{q['explanation']} [{q['source_id']}]")
    if "references" in fb.lower():
        add_slide("References", "\n".join(f"[{s['id']}] {s['title']} - {s['url']}"
                                          for s in content["sources"]))
    prs.save(out)
    return None


# ----------------------------------------------------------------------- review

EMU_PER_PT = 12700
PLACEHOLDER = re.compile(r"click to (add|edit)|lorem ipsum|\bTODO\b|<[a-z_ ]+>", re.I)
CITE = re.compile(r"\[(S\d+)\]")
ANSWER_MARK = re.compile(r"\banswer\s*:|\(correct\)|[✓✔]", re.I)


def norm(text):
    return re.sub(r"\s+", " ", text.lower()).strip()


def walk(shapes, in_group=False):
    for sh in shapes:
        if sh.shape_type == 6:  # group
            yield from walk(sh.shapes, True)
        else:
            yield sh, in_group


def slide_info(slide):
    texts, boxes, fonts = [], [], set()
    for sh, in_group in walk(slide.shapes):
        if not sh.has_text_frame:
            continue
        t = sh.text_frame.text
        texts.append(t)
        boxes.append((sh, in_group))
        for p in sh.text_frame.paragraphs:
            for r in p.runs:
                if r.font.name:
                    fonts.add(r.font.name)
    notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
    return {"text": "\n".join(texts), "boxes": boxes, "fonts": fonts, "notes": notes}


def font_pt(sh):
    sizes = [r.font.size.pt for p in sh.text_frame.paragraphs for r in p.runs if r.font.size]
    return max(sizes) if sizes else 18.0


def text_off_slide(sh, sw, sh_):
    """Does the text itself (not just its box) go past the slide edge?"""
    size = font_pt(sh) * EMU_PER_PT
    longest = max((len(p.text) for p in sh.text_frame.paragraphs), default=0)
    text_w = longest * size * 0.5
    no_wrap = sh.text_frame._txBody.bodyPr.get("wrap") == "none"   # line never wraps
    right = sh.left + 7.2 * EMU_PER_PT + (text_w if no_wrap else min(sh.width, text_w))
    lines = len(sh.text_frame.paragraphs)
    bottom = sh.top + min(sh.height, lines * size * 1.2 + 7.2 * EMU_PER_PT)
    return sh.left < -sw * 0.01 or sh.top < -sh_ * 0.01 or right > sw * 1.01 or bottom > sh_ * 1.01


def overflow(sh, slide_h):
    """Rough check from geometry: does the text need more room than the box has?"""
    tf = sh.text_frame
    size = font_pt(sh)
    width = sh.width / EMU_PER_PT - 14.4      # default left+right inset
    height = sh.height / EMU_PER_PT - 7.2     # default top+bottom inset
    if width <= 0 or not tf.text.strip():
        return False
    per_line = max(1, width / (size * 0.5))   # average glyph ~ half the font size
    lines = sum(max(1, math.ceil(len(p.text) / per_line)) for p in tf.paragraphs)
    needed = lines * size * 1.2
    body = tf._txBody.find("{http://schemas.openxmlformats.org/drawingml/2006/main}bodyPr")
    autofit = body is not None and body.find(
        "{http://schemas.openxmlformats.org/drawingml/2006/main}spAutoFit") is not None
    shrink = body is not None and body.find(
        "{http://schemas.openxmlformats.org/drawingml/2006/main}normAutofit") is not None
    if shrink:
        return False
    if autofit:   # box grows with the text: only a problem if it grows off the slide
        return sh.top / EMU_PER_PT + needed > slide_h / EMU_PER_PT
    return needed > height * 1.25 + size


def review(deck_path, content, quiz):
    """Deterministic checks (plan step 3). Returns a list of issues."""
    issues = []
    add = lambda slide, kind, sev, msg: issues.append(
        {"slide": slide, "kind": kind, "severity": sev, "message": msg})
    if not deck_path.exists():
        add(0, "no_deck", "high", "No deck.pptx was produced. Create deck.pptx.")
        return issues
    try:
        prs = Presentation(deck_path)
    except Exception as e:  # noqa: BLE001 - any parse error means a broken deck
        add(0, "broken_deck", "high", f"deck.pptx cannot be opened ({e}). Save a valid .pptx.")
        return issues
    sw, sh_ = prs.slide_width, prs.slide_height
    slides = [slide_info(s) for s in prs.slides]
    known = {s["id"] for s in content["sources"]}

    # Which slides hold quiz questions: exact match, else a close match (reworded)
    quiz_slide, reworded = {}, {}
    all_paras = [(n, p) for n, s in enumerate(slides, 1) for p in s["text"].split("\n") if p.strip()]
    similarity = lambda a, b: difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()
    for q in quiz:
        for n, s in enumerate(slides, 1):
            if norm(q["question"]) in norm(s["text"]):
                quiz_slide[q["id"]] = n
                break
        else:
            best = max(all_paras, key=lambda np: similarity(np[1], q["question"]), default=None)
            if best and similarity(best[1], q["question"]) > 0.6:
                reworded[q["id"]] = best[0]
    quiz_slides = set(quiz_slide.values()) | set(reworded.values())

    content_count = len(slides) - len(quiz_slides)
    if not SLIDES_MIN <= content_count <= SLIDES_MAX:
        add(0, "slide_count", "medium",
            f"The deck has {content_count} content slides; use {SLIDES_MIN}-{SLIDES_MAX}.")

    fonts = set().union(*(s["fonts"] for s in slides)) if slides else set()
    if len(fonts) > 2:
        add(0, "fonts", "low", f"{len(fonts)} font families used ({', '.join(sorted(fonts))}); "
            "use at most 2.")

    last = len(slides)
    cited_anywhere = set()
    for n, s in enumerate(slides, 1):
        for box, in_group in s["boxes"]:
            text = box.text_frame.text
            label = text.strip().replace("\n", " ")[:40]
            if not text.strip():
                # Only real text boxes; empty autoshapes/freeforms are decoration.
                if box.shape_type == 17 and not in_group:
                    add(n, "empty_box", "low", "Delete the empty text box or fill it.")
                continue
            if PLACEHOLDER.search(text):
                add(n, "placeholder", "medium", f'Replace the leftover placeholder text "{label}".')
            if in_group:
                continue   # group children use the group's coordinates; skip geometry
            if text_off_slide(box, sw, sh_):
                add(n, "off_slide", "medium", f'Move the text box "{label}" fully onto the slide.')
            elif overflow(box, sh_):
                add(n, "overflow", "medium", f'Text "{label}..." is too long for its box: '
                    "shorten it or make the box bigger.")
        cites = set(CITE.findall(s["text"]))
        cited_anywhere |= cites
        for bad in sorted(cites - known):
            add(n, "unknown_source", "high", f"[{bad}] is not in the source list. Use only "
                "the sources in brief.md.")
        is_content = n not in quiz_slides and n not in (1, 2, last)
        has_sentence = any(len(p.strip()) >= 60 for p in s["text"].split("\n"))
        if is_content and has_sentence and not cites:
            add(n, "no_citation", "high", "This slide states facts but has no [S#] source "
                "marker. Add the marker of the source after each fact.")

    # References slide
    ref = slides[-1] if slides else None
    if ref is None or "references" not in norm(ref["text"]):
        add(last, "no_references", "high", 'The last slide must be titled "References" and '
            "list every source as [S#] title - URL.")
    else:
        need = cited_anywhere or known
        missing = sorted(i for i in need if f"[{i}]" not in ref["text"])
        if missing:
            add(last, "references_incomplete", "high", "The References slide is missing "
                + ", ".join(f"[{i}]" for i in missing) + ".")

    # Quiz
    for q in quiz:
        n = quiz_slide.get(q["id"])
        if n is None:
            if q["id"] in reworded:
                add(reworded[q["id"]], "quiz_reworded", "high", f'{q["id"]}: the question was '
                    f'reworded. Use exactly: "{q["question"]}"')
            else:
                add(0, "quiz_missing", "high", f'{q["id"]} is missing. Add a quiz slide with: '
                    f'"{q["question"]}"')
            continue
        s = slides[n - 1]
        for o in q.get("options", []):
            if norm(o) not in norm(s["text"]):
                add(n, "quiz_options_changed", "high", f'{q["id"]}: option "{o}" is missing or '
                    "reworded. Copy the options exactly from brief.md.")
        shown = ANSWER_MARK.search(s["text"]) or (
            q["type"] == "short_answer" and norm(q["answer"]) in norm(s["text"]))
        if shown:
            add(n, "quiz_answer_shown", "high", f"{q['id']}: the answer is visible on the slide. "
                "Move it to the speaker notes.")
        if norm(q["answer"]) not in norm(s["notes"]):
            add(n, "quiz_answer_not_in_notes", "medium", f"{q['id']}: put the answer and "
                "explanation in this slide's speaker notes.")
    return issues


def high_count(issues):
    return sum(i["severity"] == "high" for i in issues)


def write_feedback(issues, path):
    by_slide = defaultdict(list)
    for i in issues:
        if i["severity"] != "app":   # quiz problems of this app's own making
            by_slide[i["slide"]].append(i)
    lines = ["# Feedback from the reviewer", "",
             "Fix every item below in previous.pptx and save the result as deck.pptx. "
             "Change nothing else. Facts, sources and quiz text must stay exactly as in brief.md.", ""]
    for n in sorted(by_slide):
        lines.append("## Whole deck" if n == 0 else f"## Slide {n}")
        lines += [f"- [{i['severity']}] {i['message']}" for i in by_slide[n]]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_report(rounds, final_round, final_issues, path, generator, mock,
                 reason="fewest high-severity issues"):
    lines = [f"# Build report", "", f"Generator: `{generator}`" + (" (mock content)" if mock else ""),
             "", "| Round | Result | High | Medium | Low | Issues by kind |",
             "| :--- | :--- | ---: | ---: | ---: | :--- |"]
    for r in rounds:
        sev = Counter(i["severity"] for i in r["issues"])
        kinds = ", ".join(f"{k} {v}" for k, v in sorted(Counter(i["kind"] for i in r["issues"]).items()))
        result = r["error"] or ("pass" if not sev["high"] else "issues")
        lines.append(f"| {r['n']} | {result} | {sev['high']} | {sev['medium']} | {sev['low']} "
                     f"| {kinds or '-'} |")
    lines += ["", f"Final deck: round {final_round} ({reason}).", "",
              "## Still open in the final deck", ""]
    order = {"app": 0, "high": 1, "medium": 2, "low": 3}
    grouped = Counter((order[i["severity"]], i["slide"], i["severity"], i["kind"], i["message"])
                      for i in final_issues)
    lines += [f"- slide {s or '-'} [{sev}] {kind}: {msg}" + (f" (x{k})" if k > 1 else "")
              for (_, s, sev, kind, msg), k in sorted(grouped.items())] or ["- none"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------------------- rounds

def run_round(out, n, content, quiz, generator, client, model, timeout,
              prev_deck=None, prev_issues=(), teacher=""):
    """One generate -> review round in out/round-n. With prev_deck, the generator gets
    previous.pptx and feedback.md (teacher text first, then the reviewer's issues)."""
    folder = out / f"round-{n}"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    shutil.copy(out / "brief.md", folder / "brief.md")
    shutil.copy(v1.TEMPLATE, folder / "template.pptx")
    has_fb = prev_deck is not None
    if has_fb:
        shutil.copy(prev_deck, folder / "previous.pptx")
        fb = folder / "feedback.md"
        write_feedback(prev_issues, fb)
        if teacher:
            fb.write_text(f"# Teacher feedback (most important)\n\n{teacher.strip()}\n\n"
                          + fb.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"[2] Round {n}: generating with {generator} ...")
    if generator == "mock":
        error = mock_generate(content, quiz, folder, has_fb)
    else:
        error = run_cli(generator, folder, has_fb, timeout)
    issues = review(folder / "deck.pptx", content, quiz)
    if client and not any(i["kind"] in ("no_deck", "broken_deck") for i in issues):
        print(f"[3] Round {n}: checking slide content against the verified facts ...")
        issues += content_check(client, model, folder / "deck.pptx", content, quiz)
    (folder / "review.json").write_text(json.dumps(issues, indent=2, ensure_ascii=False),
                                        encoding="utf-8")
    print(f"[3] Round {n}: {len(issues)} issues, {high_count(issues)} high"
          + (f" ({error})" if error else ""))
    return {"n": n, "issues": issues, "error": error}


def flagged_quiz(quiz, issues):
    """Ids of quiz questions the content check found doubtful (this app's own fault)."""
    return {q["id"] for q in quiz for i in issues
            if i["severity"] == "app" and i["message"].startswith(q["id"] + ":")}


def finalize(out, rounds, content, quiz, generator, mock, prefer_last=False):
    """Step 5: copy the best round's deck to final/ and write quiz, sources and report.
    Best = fewest high issues (later round on a tie); prefer_last = take the last round
    that has a deck (the teacher asked for that change)."""
    with_deck = [r for r in rounds if (out / f"round-{r['n']}" / "deck.pptx").exists()]
    final_dir = out / "final"
    final_dir.mkdir(exist_ok=True)
    if with_deck:
        best = with_deck[-1] if prefer_last else \
            min(with_deck, key=lambda r: (high_count(r["issues"]), -r["n"]))
        shutil.copy(out / f"round-{best['n']}" / "deck.pptx", final_dir / "deck.pptx")
        final_n, final_issues = best["n"], best["issues"]
    else:
        final_n, final_issues = "-", rounds[-1]["issues"]
    sources = {s["id"]: s for s in content["sources"]}
    write_quiz_md(quiz, sources, final_dir / "quiz.md", flagged_quiz(quiz, final_issues))
    v1.write_sources_md(content, final_dir / "sources.md", mock=mock)
    write_report(rounds, final_n, final_issues, final_dir / "report.md", generator, mock,
                 "the teacher's latest feedback" if prefer_last else "fewest high-severity issues")
    (final_dir / "state.json").write_text(json.dumps({"round": final_n, "generator": generator}),
                                          encoding="utf-8")
    print(f"[5] Final deck from round {final_n}: {final_dir}")


def round_numbers(out):
    return sorted(int(p.name.split("-")[1]) for p in out.glob("round-*")
                  if p.name.split("-")[1].isdigit())


def revise(out, teacher, generator, client, model, timeout, mock):
    """--feedback: one more round on the current final deck, led by the teacher's text."""
    pack_path = out / "content.json"
    if not pack_path.exists() or not (out / "final" / "deck.pptx").exists():
        sys.exit(f"No finished build in {out}. Build first, then send feedback.")
    content = json.loads(pack_path.read_text(encoding="utf-8"))
    quiz = content.pop("quiz")
    content.pop("claims", None)
    nums = round_numbers(out)
    rounds = [{"n": k, "error": None, "issues": json.loads(
        (out / f"round-{k}" / "review.json").read_text(encoding="utf-8"))}
        for k in nums if (out / f"round-{k}" / "review.json").exists()]
    state = out / "final" / "state.json"
    final_n = json.loads(state.read_text(encoding="utf-8")).get("round") if state.exists() else None
    prev_issues = next((r["issues"] for r in rounds if r["n"] == final_n),
                       rounds[-1]["issues"] if rounds else [])
    n = (nums[-1] if nums else 0) + 1
    print(f"[4] Teacher feedback -> round {n}")
    rounds.append(run_round(out, n, content, quiz, generator, client, model, timeout,
                            prev_deck=out / "final" / "deck.pptx", prev_issues=prev_issues,
                            teacher=teacher))
    finalize(out, rounds, content, quiz, generator, mock, prefer_last=True)


# ------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--topic", required=True, help="Lecture topic")
    ap.add_argument("--generator", choices=list(GENERATORS), default="mock",
                    help="Who writes the slides (default: mock = v1 deck builder)")
    ap.add_argument("--rounds", type=int, default=2, help="Max generate/review rounds (default 2)")
    ap.add_argument("--mock", action="store_true",
                    help="Use sample_content.json + sample_quiz.json, no Gemini calls")
    ap.add_argument("--out", help="Output folder (default: outputs/<topic>)")
    ap.add_argument("--model", default=v1.os.environ.get("GEMINI_MODEL", v1.DEFAULT_MODEL),
                    help=f"Gemini model (default: {v1.DEFAULT_MODEL})")
    ap.add_argument("--timeout", type=int, default=900,
                    help="Seconds one generator round may take (default 900)")
    ap.add_argument("--fresh", action="store_true",
                    help="Redo research + quiz even if content.json exists")
    ap.add_argument("--feedback", metavar="TEXT",
                    help="Teacher feedback: run one more round on the current final deck")
    args = ap.parse_args()

    if not v1.TEMPLATE.exists():
        sys.exit(f"Template not found: {v1.TEMPLATE} (see README).")

    out = Path(args.out) if args.out else ROOT / "outputs" / v1.slugify(args.topic)
    out.mkdir(parents=True, exist_ok=True)
    client = None if args.mock else v1.gemini_client()

    if args.feedback:
        revise(out, args.feedback, args.generator, client, args.model, args.timeout, args.mock)
        return

    # 1. Content pack + 1b. quiz
    cached = out / "content.json"
    if args.mock:
        content = json.loads(v1.SAMPLE.read_text(encoding="utf-8"))
        if args.topic.lower() != content["topic"].lower():
            print(f"Note: --mock always uses the sample topic '{content['topic']}'.")
        quiz = json.loads(SAMPLE_QUIZ.read_text(encoding="utf-8"))
    elif cached.exists() and not args.fresh and json.loads(
            cached.read_text(encoding="utf-8")).get("live_topic") == args.topic:
        content = json.loads(cached.read_text(encoding="utf-8"))
        quiz = content.pop("quiz")
        print(f"[1] Reusing {cached} (use --fresh to redo research)")
    else:
        content = v1.research(args.topic, args.model)
        print(f"[1b] Writing the quiz from {sum(c['status'] == 'verified' for c in claims_of(content))} "
              "verified claims ...")
        quiz = make_quiz(client, args.model, content)
        content["live_topic"] = args.topic
    content.pop("claims", None)
    problems = check_quiz(quiz, content)
    if problems:
        sys.exit("Quiz check failed:\n  " + "\n  ".join(problems))
    pack = dict(content, claims=claims_of(content), quiz=quiz)
    (out / "content.json").write_text(json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8")
    write_brief(content, quiz, out / "brief.md")
    sources = {s["id"]: s for s in content["sources"]}
    write_quiz_md(quiz, sources, out / "quiz.md")
    print(f"[1] Content pack: {len(usable_claims(content))} usable claims, {len(quiz)} quiz questions")

    # 2-4. Generate -> review -> feedback
    for old in out.glob("round-*"):   # rounds from an earlier run would look like this run's
        shutil.rmtree(old)
    rounds = []
    for n in range(1, args.rounds + 1):
        prev = out / f"round-{n - 1}" / "deck.pptx" if n > 1 else None
        r = run_round(out, n, content, quiz, args.generator, client, args.model, args.timeout,
                      prev_deck=prev, prev_issues=rounds[-1]["issues"] if rounds else ())
        rounds.append(r)
        if r["error"] and not (out / f"round-{n}" / "deck.pptx").exists():
            break
        if high_count(r["issues"]) == 0:
            break

    # 5. Final: fewest high issues; on a tie, the later round
    finalize(out, rounds, content, quiz, args.generator, args.mock)


if __name__ == "__main__":
    main()
