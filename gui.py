"""Learning Material Studio GUI: a Streamlit front end for studio.py.

    uv run streamlit run gui.py

The GUI runs studio.py as a subprocess and reads the files it writes in outputs/<slug>/.
See dev/plans/GUI_implementation_plan.md.
"""

import os
import subprocess
import sys
from pathlib import Path

import streamlit as st

import build_deck as v1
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
    build = st.button("Build", type="primary", use_container_width=True,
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
if not (final / "deck.pptx").exists():
    st.info("Set the topic in the sidebar and press **Build**.")
else:
    st.success(f"Materials for **{topic}** are in `{out.relative_to(ROOT)}`.")
