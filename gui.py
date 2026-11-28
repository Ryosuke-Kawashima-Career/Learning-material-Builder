"""Learning Material Studio GUI: a Streamlit front end for studio.py.

    uv run streamlit run gui.py

The GUI runs studio.py as a subprocess and reads the files it writes in outputs/<slug>/.
See dev/plans/GUI_implementation_plan.md.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import streamlit as st
from pptx import Presentation

import build_deck as v1
import preview
import studio

ROOT = Path(__file__).parent

st.set_page_config(page_title="Learning Material Studio", layout="wide",
                   initial_sidebar_state="expanded")


def run_studio(args, label):
    """Run studio.py with args, streaming its output into a status box.
    Returns (exit code, log text)."""
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    cmd = [sys.executable, "-u", str(ROOT / "studio.py"), *args]
    lines = []
    with st.status(label, expanded=True) as status:
        box = st.empty()
        proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                text=True, encoding="utf-8", errors="replace")
        for line in proc.stdout:
            lines.append(line.rstrip())
            box.code("\n".join(lines[-40:]), language=None)
        code = proc.wait()
        if code == 0:
            status.update(label=f"{label}: done", state="complete", expanded=False)
        else:
            status.update(label=f"{label}: failed (exit code {code})", state="error")
    return code, "\n".join(lines)


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else "_Not written yet._"


def flat(text):
    return str(text).replace("\n", " ")


def show_section(sec):
    """One content section from content.json: every text field except title/citations."""
    if "left" in sec:   # comparison: two columns
        left, right = st.columns(2)
        left.markdown(f"**{flat(sec['left_title'])}**\n\n{sec['left']}")
        right.markdown(f"**{flat(sec['right_title'])}**\n\n{sec['right']}")
        return
    for key, value in sec.items():
        if key in ("title", "citations"):
            continue
        if isinstance(value, list):
            st.markdown("\n".join(f"- {flat(v)}" for v in value))
        elif key == "callout_title":
            st.markdown(f"**{flat(value)}**")
        elif key == "subtitle":
            st.caption(flat(value))
        else:
            st.markdown(flat(value))


def show_content(pack):
    claims = pack.get("claims", [])
    verified = sum(c["status"] == "verified" for c in claims)
    st.caption(f"{verified} of {len(claims)} claims verified, {len(pack.get('sources', []))} "
               "sources. Only verified and partially verified claims go into the slides.")
    for key in v1.DECK:
        sec = pack.get(key)
        if not isinstance(sec, dict) or key in ("cover", "closing"):
            continue
        with st.expander(flat(sec.get("title", key)), expanded=key == "intro"):
            show_section(sec)
    st.subheader("Claims and fact-check")
    st.dataframe(
        [{"id": c["id"], "section": c["section"], "status": c["status"],
          "claim": c["claim"], "source": c.get("source_id") or "-", "note": c.get("note", "")}
         for c in claims],
        hide_index=True, width="stretch",
        column_config={"claim": st.column_config.TextColumn(width="large")})


def show_slides(deck):
    """Slide viewer: PowerPoint-rendered images, or text cards if that fails."""
    slides = [studio.slide_info(s) for s in Presentation(deck).slides]
    try:
        images = preview.export_pngs(deck)
    except Exception as e:  # noqa: BLE001 - no PowerPoint, COM error, ...
        images = []
        st.warning(f"No slide images (PowerPoint export failed: {e}). Showing slide text.")
    n = len(slides)
    pick = st.slider("Slide", 1, n, 1, key=f"slide-{deck.stat().st_mtime_ns}") if n > 1 else 1
    info = slides[pick - 1]
    if len(images) == n:
        st.image(str(images[pick - 1]), width="stretch")
    else:
        with st.container(border=True):
            st.markdown(info["text"].replace("\n", "  \n") or "_(no text)_")
    if info["notes"].strip():
        with st.expander("Speaker notes"):
            st.text(info["notes"])
    st.download_button("Download deck.pptx", deck.read_bytes(), file_name="deck.pptx",
                       mime="application/vnd.openxmlformats-officedocument."
                            "presentationml.presentation")


def show_results(out):
    final = out / "final"
    pack = json.loads((out / "content.json").read_text(encoding="utf-8"))
    tabs = st.tabs(["Slides", "Content", "Quiz", "Sources", "Review"])
    with tabs[0]:
        show_slides(final / "deck.pptx")
    with tabs[1]:
        show_content(pack)
    with tabs[2]:
        st.markdown(read(final / "quiz.md"))
    with tabs[3]:
        st.markdown(read(final / "sources.md"))
    with tabs[4]:
        st.markdown(read(final / "report.md"))


# ------------------------------------------------------------------ 1. inputs

with st.sidebar:
    st.header("Lecture")
    topic = st.text_input("Topic", value="Intro to RAG")
    generator = st.selectbox("Slide generator", list(studio.GENERATORS),
                             index=list(studio.GENERATORS).index("mock"),
                             help="mock = built-in deck builder, no external CLI")
    rounds = st.number_input("Review rounds", min_value=1, max_value=5, value=2)
    mock = st.checkbox("Mock content (no Gemini calls)", value=True,
                       help="Uses sample_content.json and sample_quiz.json (topic: Intro to RAG)")
    fresh = st.checkbox("Fresh research", value=False,
                        help="Redo research and quiz even if this topic was built before")
    build = st.button("Build", type="primary", width="stretch",
                      disabled=not topic.strip())

out = ROOT / "outputs" / v1.slugify(topic)
st.session_state.setdefault("settings", {})

st.title("Learning Material Studio")

# --------------------------------------------------------------- 2. build button

if build:
    args = ["--topic", topic, "--generator", generator, "--rounds", str(rounds),
            "--out", str(out)]
    args += ["--mock"] if mock else []
    args += ["--fresh"] if fresh else []
    code, log = run_studio(args, f"Building '{topic}' with {generator}")
    if code != 0:
        st.error("The build failed. Last lines of the log:")
        st.code("\n".join(log.splitlines()[-15:]), language=None)
    st.session_state["settings"] = {"topic": topic, "generator": generator, "mock": mock}

# ------------------------------------------------------------------- 3. results

final = out / "final"
built = (final / "deck.pptx").exists()
if not built:
    st.info("Set the topic in the sidebar and press **Build**.")
else:
    st.success(f"Materials for **{topic}** are in `{out.relative_to(ROOT)}`.")
    show_results(out)

# ------------------------------------------------------------------ 4. feedback chat


def round_summary(out):
    """One line about the final round: which round, how many issues of each severity."""
    state = out / "final" / "state.json"
    n = json.loads(state.read_text(encoding="utf-8"))["round"] if state.exists() else "?"
    review_file = out / f"round-{n}" / "review.json"
    issues = json.loads(review_file.read_text(encoding="utf-8")) if review_file.exists() else []
    count = {s: sum(i["severity"] == s for i in issues) for s in ("high", "medium", "low")}
    return (f"Round {n} is done and the slides above are updated. The reviewer still finds "
            f"{count['high']} high, {count['medium']} medium and {count['low']} low issues "
            "(details in the Review tab).")


st.divider()
st.subheader("Feedback to the slide generator")
history = st.session_state.setdefault("chat", {}).setdefault(str(out), [])
for msg in history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["text"])
if not history:
    st.caption("Tell the generator what to change, e.g. \"Make slide 4 shorter\" or "
               "\"Add a diagram of the RAG pipeline\". Each message runs one more round.")

text = st.chat_input("Your feedback on the slides" if built else "Build the slides first",
                     disabled=not built)
if text:
    history.append({"role": "user", "text": text})
    with st.chat_message("user"):
        st.markdown(text)
    args = ["--topic", topic, "--generator", generator, "--out", str(out), "--feedback", text]
    args += ["--mock"] if mock else []
    code, log = run_studio(args, f"Revising the slides with {generator}")
    if code == 0:
        reply = round_summary(out)
    else:
        reply = "The revision failed:\n```\n" + "\n".join(log.splitlines()[-10:]) + "\n```"
    history.append({"role": "assistant", "text": reply})
    st.rerun()   # redraw the tabs with the new deck
