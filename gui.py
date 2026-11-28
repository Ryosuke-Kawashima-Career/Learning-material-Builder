"""Learning Material Studio GUI: a Streamlit front end for studio.py.

    uv run streamlit run gui.py

The GUI starts studio.py as a background process (log in outputs/<slug>/run.log) and reads
the files it writes in outputs/<slug>/, so the page stays usable while a build runs.
See dev/plans/GUI_implementation_plan.md and dev/plans/GUI_fixes_plan.md.
"""

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import streamlit as st
from pptx import Presentation

import build_deck as v1
import preview
import studio

ROOT = Path(__file__).parent
OUTPUTS = ROOT / "outputs"
NEW = "➕ New lecture"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

st.set_page_config(page_title="Learning Material Studio", layout="wide",
                   initial_sidebar_state="expanded")


# -------------------------------------------------------------- background jobs

@st.cache_resource
def registry():
    """Running and finished studio.py processes, shared by all reruns and browser tabs."""
    return {"jobs": {}, "lock": threading.Lock()}


def job_of(out):
    return registry()["jobs"].get(str(out))


def is_running(out):
    job = job_of(out)
    return job is not None and job["proc"].poll() is None


def any_running():
    return any(j["proc"].poll() is None for j in registry()["jobs"].values())


def start_job(out, args, kind, text=""):
    """Start studio.py in the background; its output goes to out/run.log."""
    out.mkdir(parents=True, exist_ok=True)
    log = out / "run.log"
    fh = open(log, "w", encoding="utf-8")  # noqa: SIM115 - closed when the job finishes
    env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen([sys.executable, "-u", str(ROOT / "studio.py"), *args],
                            cwd=ROOT, env=env, stdout=fh, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL)
    registry()["jobs"][str(out)] = {"proc": proc, "fh": fh, "log": log, "kind": kind,
                                    "text": text, "start": time.time(), "end": None,
                                    "handled": False}


def tail(path, n=15):
    if not path.exists():
        return ""
    return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])


def finish_jobs():
    """Close finished jobs once: write the chat reply of a feedback round.
    Returns True if any job finished since the last call."""
    reg, changed = registry(), False
    with reg["lock"]:
        for key, job in reg["jobs"].items():
            if job["handled"] or job["proc"].poll() is None:
                continue
            job["handled"], job["end"], changed = True, time.time(), True
            job["fh"].close()
            if job["kind"] == "feedback":
                out = Path(key)
                if job["proc"].returncode == 0:
                    reply = round_summary(out)
                else:
                    reply = "The revision failed:\n```\n" + tail(job["log"], 10) + "\n```"
                add_chat(out, "assistant", reply)
    return changed


# ------------------------------------------------------------------- lecture files

def load_json(path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def lectures():
    """Lecture folders in outputs/, newest first."""
    running = {Path(k).name for k in registry()["jobs"]}
    dirs = [d for d in OUTPUTS.glob("*") if d.is_dir() and
            ((d / "content.json").exists() or (d / "run.log").exists() or d.name in running)]
    return sorted(dirs, key=lambda d: d.stat().st_mtime, reverse=True)


def lecture_topic(out):
    pack = load_json(out / "content.json", {})
    return pack.get("live_topic") or pack.get("topic") or out.name


def finished_rounds(out):
    """Round numbers whose review is written, i.e. whose deck is complete."""
    return [n for n in studio.round_numbers(out) if (out / f"round-{n}" / "review.json").exists()]


def current_deck(out):
    """(deck path, caption) to show: the newest finished round while a job runs, else final."""
    final = out / "final" / "deck.pptx"
    if is_running(out):
        done = [n for n in finished_rounds(out) if (out / f"round-{n}" / "deck.pptx").exists()]
        if done:
            return out / f"round-{done[-1]}" / "deck.pptx", \
                f"Round {done[-1]} deck. A newer round is still running."
        if final.exists():
            return final, "Previous final deck. The new one is still being made."
        return None, "No deck yet. The first round is still running."
    if final.exists():
        state = load_json(out / "final" / "state.json", {})
        return final, f"Final deck (round {state.get('round', '?')})."
    return None, ("No deck was made. The Review tab and the logs in the Files tab "
                  "(generator.log, run.log) show why.")


def final_issues(out):
    state = load_json(out / "final" / "state.json", {})
    return load_json(out / f"round-{state.get('round')}" / "review.json", []) or []


def round_summary(out):
    """One line about the final round: which round, how many issues of each severity."""
    n = load_json(out / "final" / "state.json", {}).get("round", "?")
    issues = load_json(out / f"round-{n}" / "review.json", []) or []
    count = {s: sum(i["severity"] == s for i in issues) for s in ("high", "medium", "low")}
    return (f"Round {n} is done and the slides above are updated. The reviewer still finds "
            f"{count['high']} high, {count['medium']} medium and {count['low']} low issues "
            "(details in the Review tab).")


def add_chat(out, role, text):
    path = out / "chat.json"
    history = load_json(path, []) or []
    history.append({"role": role, "text": text})
    path.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def md_link(text, url):
    text = str(text).replace("[", "\\[").replace("]", "\\]")
    return f"[{text}](<{url}>)" if url else text


# ------------------------------------------------------------------------ views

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
    urls = {s["id"]: s.get("url") for s in pack.get("sources", [])}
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
        [{"id": c["id"], "section": c["section"], "status": c["status"], "claim": c["claim"],
          "source": c.get("source_id") or "-", "link": urls.get(c.get("source_id")),
          "note": c.get("note", "")} for c in claims],
        hide_index=True, width="stretch",
        column_config={"claim": st.column_config.TextColumn(width="large"),
                       "link": st.column_config.LinkColumn("link", display_text="open")})


def show_quiz(pack, out):
    quiz = pack.get("quiz", [])
    sources = {s["id"]: s for s in pack.get("sources", [])}
    flagged = studio.flagged_quiz(quiz, final_issues(out))
    st.caption(f"{len(quiz)} questions, each built from one verified claim. "
               "Answers are only in the speaker notes of the quiz slides.")
    for i, q in enumerate(quiz, 1):
        with st.container(border=True):
            badge = " :orange-badge[check this question]" if q["id"] in flagged else ""
            st.markdown(f"**{i}. {q['question']}**{badge}")
            if q.get("options"):
                st.markdown("\n".join(f"- {'ABCD'[j]}. {o}" for j, o in enumerate(q["options"])))
            src = sources.get(q.get("source_id"), {})
            with st.expander("Answer and source"):
                st.markdown(f"**{q['answer']}**. {q['explanation']}  \nSource: "
                            + md_link(f"[{q.get('source_id')}] {src.get('title', '?')}",
                                      src.get("url")))


def show_sources(pack):
    sources = pack.get("sources", [])
    st.caption("Click a link to check the source. URL check: ok = loads, blocked = exists but "
               "refuses bots, broken = not found.")
    st.dataframe(
        [{"id": s["id"], "title": s["title"], "link": s.get("url"),
          "primary": bool(s.get("primary")), "URL check": s.get("url_status", "-")}
         for s in sources],
        hide_index=True, width="stretch",
        column_config={"title": st.column_config.TextColumn(width="large"),
                       "link": st.column_config.LinkColumn("link", width="medium")})
    pages = pack.get("search_results") or []
    if pages:
        st.subheader("Pages found by Google Search during research")
        st.markdown("\n".join(f"- {md_link(p['title'], p['url'])}" for p in pages))


def show_review(out):
    rows = []
    for n in finished_rounds(out):
        issues = load_json(out / f"round-{n}" / "review.json", []) or []
        rows.append({"round": n, **{s: sum(i["severity"] == s for i in issues)
                                    for s in ("high", "medium", "low")}})
    report = out / "final" / "report.md"
    if is_running(out) or not report.exists():
        st.caption("Issues per finished round (the full report is written at the end).")
        if rows:
            st.dataframe(rows, hide_index=True)
        else:
            st.info("No round finished yet.")
    else:
        st.markdown(report.read_text(encoding="utf-8"))


def show_slides(deck, key):
    """Slide viewer: PowerPoint-rendered images, or text cards if that fails."""
    try:
        slides = [studio.slide_info(s) for s in Presentation(deck).slides]
    except Exception as e:  # noqa: BLE001 - deck still being written or broken
        st.warning(f"This deck can't be opened right now ({e}). Try again in a moment.")
        return
    if not slides:
        st.info("The deck has no slides.")
        return
    try:
        images = preview.export_pngs(deck)
    except Exception as e:  # noqa: BLE001 - no PowerPoint, COM error, ...
        images = []
        st.warning(f"No slide images (PowerPoint export failed: {e}). Showing slide text.")
    n = len(slides)
    mtime = deck.stat().st_mtime_ns
    pick = st.slider("Slide", 1, n, 1, key=f"{key}-slide-{mtime}") if n > 1 else 1
    info = slides[pick - 1]
    if len(images) == n:
        st.image(str(images[pick - 1]), width="stretch")
    else:
        with st.container(border=True):
            st.markdown(info["text"].replace("\n", "  \n") or "_(no text)_")
    if info["notes"].strip():
        with st.expander("Speaker notes"):
            st.text(info["notes"])
    st.download_button(f"Download {deck.name}", deck.read_bytes(), file_name=deck.name,
                       mime=PPTX_MIME, key=f"{key}-dl-{mtime}")


def show_files(out):
    files = sorted((p for p in out.rglob("*") if p.is_file()
                    and "preview" not in p.relative_to(out).parts),
                   key=lambda p: (p.parent != out / "final", str(p.relative_to(out))))
    if not files:
        st.info("No files yet.")
        return
    labels = [p.relative_to(out).as_posix() for p in files]
    left, right = st.columns([4, 1])
    pick = left.selectbox("File", labels, key=f"file-{out.name}")
    if hasattr(os, "startfile") and right.button("Open folder", width="stretch"):
        os.startfile(out)  # noqa: S606 - local demo app, opens Explorer
    path = out / pick
    suffix = path.suffix.lower()
    if suffix == ".pptx":
        show_slides(path, key=f"files-{pick}")
        return
    if suffix == ".md":
        with st.container(border=True):
            st.markdown(path.read_text(encoding="utf-8", errors="replace"))
    elif suffix == ".json":
        st.json(load_json(path, {}), expanded=1)
    elif suffix in (".log", ".py", ".txt"):
        st.code(path.read_text(encoding="utf-8", errors="replace")[-20000:], language=None,
                height=400)
    else:
        st.caption("No preview for this file type.")
    st.download_button(f"Download {path.name}", path.read_bytes(), file_name=path.name,
                       key=f"files-dl-{pick}")


def show_results(out):
    pack = load_json(out / "content.json")
    tabs = st.tabs(["Slides", "Content", "Quiz", "Sources", "Review", "Files"])
    not_ready = "Not ready yet: research and quiz are still running."
    with tabs[0]:
        deck, caption = current_deck(out)
        st.caption(caption)
        if deck:
            show_slides(deck, key="slides")
    for tab, show in ((tabs[1], lambda: show_content(pack)), (tabs[2], lambda: show_quiz(pack, out)),
                      (tabs[3], lambda: show_sources(pack))):
        with tab:
            if pack:
                show()
            else:
                st.info(not_ready)
    with tabs[4]:
        show_review(out)
    with tabs[5]:
        show_files(out)


def snapshot(out):
    """What's on disk for a lecture; a change means the page should redraw."""
    return ((out / "content.json").exists(), tuple(finished_rounds(out)))


@st.fragment(run_every=2)
def progress_panel(out):
    """Polls every 2 s while any job runs; redraws the whole page when something changes."""
    changed = finish_jobs()
    snap = snapshot(out) if out else None
    if out and st.session_state.get(f"snap-{out}") not in (None, snap):
        changed = True
    if out:
        st.session_state[f"snap-{out}"] = snap
    if changed:
        st.rerun(scope="app")
    job = job_of(out) if out else None
    if job and job["proc"].poll() is None:
        what = "Building" if job["kind"] == "build" else "Revising the slides"
        secs = int(time.time() - job["start"])
        with st.status(f"{what}: {secs // 60}:{secs % 60:02d} so far. You can keep using "
                       "the page.", state="running", expanded=True):
            st.code(tail(job["log"]) or "starting ...", language=None)


def last_run_banner(out):
    job = job_of(out)
    if not job or job["proc"].poll() is None:
        return
    secs = int((job["end"] or time.time()) - job["start"])
    what = "Build" if job["kind"] == "build" else "Revision"
    if job["proc"].returncode == 0:
        st.success(f"{what} finished in {secs // 60}:{secs % 60:02d}.")
    else:
        st.error(f"{what} failed (exit code {job['proc'].returncode}). Last lines of run.log:")
        st.code(tail(job["log"]), language=None)


# ------------------------------------------------------------------------- page

finish_jobs()

with st.sidebar:
    st.header("Lecture")
    folders = lectures()
    names = [NEW] + [d.name for d in folders]
    if "goto" in st.session_state:   # set by Build: show the lecture just started
        st.session_state["lecture"] = st.session_state.pop("goto")
    if st.session_state.get("lecture") not in names:
        st.session_state["lecture"] = names[1] if len(names) > 1 else NEW
    choice = st.selectbox("Lecture", names, key="lecture", label_visibility="collapsed",
                          format_func=lambda n: n if n == NEW else
                          ("⏳ " if is_running(OUTPUTS / n) else "") + n)
    if choice == NEW:
        topic = st.text_input("Topic", placeholder="e.g. Intro to RAG")
        out = OUTPUTS / v1.slugify(topic) if topic.strip() else None
        if out and out.exists():
            st.caption(f"`outputs/{out.name}` already exists; Build replaces its rounds.")
    else:
        out = OUTPUTS / choice
        topic = lecture_topic(out)
        st.caption(f"Topic: **{topic}**")
    st.divider()
    generator = st.selectbox("Slide generator", list(studio.GENERATORS),
                             index=list(studio.GENERATORS).index("mock"),
                             help="mock = built-in deck builder, no external CLI. Also used "
                                  "for chat feedback.")
    rounds = st.number_input("Review rounds", min_value=1, max_value=5, value=2)
    mock = st.checkbox("Mock content (no Gemini calls)", value=True,
                       help="Uses sample_content.json and sample_quiz.json (topic: Intro to RAG)")
    fresh = st.checkbox("Fresh research", value=False,
                        help="Redo research and quiz even if this topic was built before")
    busy = out is not None and is_running(out)
    build = st.button("Build" if choice == NEW else "Rebuild", type="primary",
                      width="stretch", disabled=out is None or busy,
                      help="This lecture is still running." if busy else None)

st.title("Learning Material Studio")

if build:
    args = ["--topic", topic, "--generator", generator, "--rounds", str(rounds),
            "--out", str(out)]
    args += ["--mock"] if mock else []
    args += ["--fresh"] if fresh else []
    start_job(out, args, "build")
    st.session_state["goto"] = out.name
    st.rerun()

if any_running():
    progress_panel(out)

if out is None or not out.exists():
    st.info("Pick a lecture in the sidebar, or enter a topic and press **Build**.")
    st.stop()

st.subheader(topic)
last_run_banner(out)
show_results(out)

# ------------------------------------------------------------------ feedback chat

st.divider()
st.subheader("Feedback to the slide generator")
history = load_json(out / "chat.json", []) or []
for msg in history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["text"])
if not history:
    st.caption("Tell the generator what to change, e.g. \"Make slide 4 shorter\" or "
               "\"Add a diagram of the RAG pipeline\". Each message runs one more round.")

can_chat = (out / "final" / "deck.pptx").exists() and not busy
hint = ("Wait for the current run to finish" if busy else
        "Your feedback on the slides" if can_chat else "Build the slides first")
text = st.chat_input(hint, disabled=not can_chat)
if text:
    add_chat(out, "user", text)
    args = ["--topic", topic, "--generator", generator, "--out", str(out), "--feedback", text]
    args += ["--mock"] if mock else []
    start_job(out, args, "feedback", text)
    st.rerun()
