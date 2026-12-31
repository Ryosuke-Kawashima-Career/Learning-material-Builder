> **Historical record**, copied from `dev_old/plans/GUI_implementation_plan.md`. Paths and status are as they were when written. The files one level up are current.

# GUI Implementation Plan (minimum, fastest)

Idea: [GUI_implementation.md](idea.md)

## Context

`build_deck.py` (research + fact-check, Gemini) and `studio.py` (content pack, quiz, external
LLM CLI slide generation, review/feedback loop) work from the command line only. For a demo,
teachers need one page where they type a topic, press a button, read the generated content /
quiz / sources, see the slides, and send feedback in a chat box. The GUI must reuse the CLI
pipeline as is, not reimplement it.

## Approach

- **One file `gui.py`, Streamlit.** Fastest path to inputs, buttons, tabs, images, chat. Run:
  `uv run streamlit run gui.py`.
- **Link to the CLI by subprocess**, not by import: the GUI runs
  `uv run python -u studio.py ... --out outputs/<slug>` with `subprocess.Popen` and streams its
  stdout lines into the page. The CLI stays the single source of truth; long CLI rounds
  (claude/codex can take minutes) don't tangle with Streamlit reruns.
- **The GUI reads results from files** the CLI already writes in `outputs/<slug>/`.
- **Only one backend change:** a `--feedback "text"` mode in `studio.py` for the chat box.
- New deps: `uv add streamlit pywin32` (pywin32 only for the slide preview).

## How each CLI tool links to the GUI

| Pipeline part | Code that already does it | GUI trigger | Files the GUI reads |
| :--- | :--- | :--- | :--- |
| Sources + content (research, fact-check) | `build_deck.research()` called from `studio.main()` step 1 | Build button | `outputs/<slug>/content.json` (sections, `claims` with status, `sources`), `final/sources.md` |
| Quiz | `studio.make_quiz()` + `check_quiz()` step 1b | Build button | `content.json["quiz"]`, `final/quiz.md` |
| Slides (external CLI) + review | `studio.run_cli()` / `mock_generate()`, `review()`, `content_check()` steps 2-5 | Build button (`--generator`, `--rounds`) | `final/deck.pptx`, `final/report.md`, `round-N/review.json` |
| Teacher feedback | **new** `studio.py --feedback` | Chat box | same files, refreshed |

Command the Build button runs (`slug = build_deck.slugify(topic)`):
```
uv run python -u studio.py --topic "<topic>" --generator <g> --rounds <n> [--mock] [--fresh] --out outputs/<slug>
```
Set `PYTHONUNBUFFERED=1` so `[1] ... [5]` progress lines arrive live.

## GUI components to build (`gui.py`)

1. **Topic input panel** (`st.sidebar`): `text_input` topic, `selectbox` generator
   (`mock`, `claude`, `codex`, `gemini` — from `studio.GENERATORS`), `number_input` rounds
   (default 2), `checkbox` "Mock content (no Gemini)", `checkbox` "Fresh research".
2. **Build button**: `st.button("Build")` → Popen the command above; show lines in
   `st.status(...)` with `st.code` log; on exit code ≠ 0 show `st.error` with the last lines.
   Store `out` folder in `st.session_state`.
3. **Generated output section** (`st.tabs`):
   - *Content*: per section of `content.json` (intro, key_points, …) title + text; claims
     table (`st.dataframe`: id, claim, status, source_id) — unverified rows visible at a glance.
   - *Quiz*: `st.markdown(final/quiz.md)`.
   - *Sources*: `st.markdown(final/sources.md)`.
   - *Review*: `st.markdown(final/report.md)`.
4. **Presentation preview**: export `final/deck.pptx` to PNGs with PowerPoint COM
   (`win32com.client.Dispatch("PowerPoint.Application")`, `Presentations.Open(..., WithWindow=False)`,
   `pres.Export(folder, "PNG")`) into `final/preview/`, cache by deck mtime, show with
   `st.image` + slide `st.select_slider`. PowerPoint is installed here; LibreOffice is not.
   **Fallback** if COM fails: text cards per slide using `studio.slide_info()` (text + notes).
   Plus `st.download_button` for `deck.pptx`.
5. **Feedback chat box**: `st.chat_input` + `st.chat_message` history in `session_state`.
   On submit → Popen `studio.py --topic ... --generator <g> --out outputs/<slug> --feedback "<text>"`,
   stream log, then reply in chat with the new round's summary (last row of `report.md`:
   high/medium/low counts) and refresh tabs + preview.

## Backend change in `studio.py`

Refactor only the round loop so it can be called twice:

- Extract the body of the `for n in range(...)` loop (lines ~611-640) into
  `run_round(out, n, content, quiz, generator, client, timeout, extra_feedback="")`
  returning the round dict; extract step 5 (lines ~641-656) into
  `finalize(out, rounds, content, quiz, sources, generator, mock, prefer_last=False)`.
- Add `--feedback TEXT` to argparse. When set:
  1. load `out/content.json` (pop `quiz`), error if missing ("Build first");
  2. `n` = highest existing `round-*` + 1; previous deck = `final/deck.pptx`;
  3. `feedback.md` = `## Teacher feedback\n<text>\n\n` + the reviewer issues of the last round
     (reuse `write_feedback`, then prepend the teacher text);
  4. `run_round(...)` once, then `finalize(..., prefer_last=True)` — the teacher asked for the
     change, so the new deck becomes final if it exists. Rebuild `rounds` from existing
     `round-*/review.json` so `report.md` lists all rounds.
- `main()` normal path keeps today's behaviour (still deletes old rounds on a full build).

Note: with `--generator mock`, `mock_generate` only reacts to the words "quiz"/"references"
in feedback, so the mock demo shows a change only for those; real changes need claude/codex.

## Build order (each step demoable)

1. `studio.py`: `run_round` / `finalize` refactor + `--feedback`; test from the terminal.
2. `gui.py`: sidebar inputs + Build button + live log.
3. Output tabs (content, quiz, sources, review).
4. Slide preview (COM export + text fallback) + download.
5. Chat box wired to `--feedback`.
6. README: add "GUI" section with the run command.

## Verification

- CLI: `uv run studio.py --topic "Intro to RAG" --mock --generator mock --out outputs/gui-test`
  then `uv run studio.py --topic "Intro to RAG" --mock --generator mock --out outputs/gui-test --feedback "Add the quiz and references slides"`
  → `round-N+1/` exists, `feedback.md` starts with the teacher text, `final/report.md` has all rounds.
- GUI: `uv run streamlit run gui.py`, open http://localhost:8501 in the built-in browser:
  Build in mock mode → tabs filled, preview shows slide images, chat message produces a new
  round and refreshed preview. Then one run with `--generator claude` and real Gemini content.
