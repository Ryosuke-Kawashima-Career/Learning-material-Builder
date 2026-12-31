> **Historical record**, copied from `dev_old/plans/GUI_fixes_plan.md`. Paths and status are as they were when written. The files one level up are current.

# GUI Fixes Plan: background runs, lecture library, clickable references


## Context

Testing `gui.py` (commits d8c69f9, bed8de3) showed three flaws:

1. **The page is blocked while a build or feedback round runs.** `run_studio()` in `gui.py`
   runs `studio.py` and reads its output inside the Streamlit script, so nothing below the
   status box renders until the run ends (a Claude round takes ~3-4 min). Clicking any widget
   reruns the script, which abandons the log stream while the child process keeps running.
   Partial results are hidden too: `studio.py` writes `content.json`, `quiz.md` and `brief.md`
   right after research (step 1), and a `round-N/deck.pptx` per round, but the GUI only shows
   results once `final/deck.pptx` exists.
2. **Lectures built earlier can't be browsed.** The view is tied to the Topic text box; there
   is no list of `outputs/*` lectures and no way to see the files of a lecture.
3. **References are plain text.** Sources tab and quiz show URLs as text from
   `sources.md` / `quiz.md`; the claims table shows only `S1`.

Decisions from the user: keep the page usable during a run, showing **both** the running
lecture's partial results and other lectures; links are needed **in the GUI** (not in the .md
files or the deck).

## Candidate solutions (recommended first)

| Flaw | Candidates | Pick |
| :--- | :--- | :--- |
| 1. Blocked page | **A. Background subprocess + log file + `st.fragment(run_every=2)` poller**; B. Python thread running `run_studio` with `add_script_run_ctx`; C. Separate job server (FastAPI/queue) | **A**: no new deps, survives reruns, a crash in the CLI can't take down the GUI |
| 2. Browse lectures | **A. Sidebar "Lecture" picker of `outputs/*` + a Files tab**; B. Streamlit multipage app (`pages/`) with a Library page; C. Only an "Open folder" button | **A**: smallest change, keeps one page |
| 3. Links | **A. Render sources/quiz/claims from `content.json` with `st.column_config.LinkColumn` and Markdown links**; B. Regex-rewrite `sources.md`/`quiz.md` before display; C. Change the .md writers to `[title](url)` | **A**: structured data, no fragile parsing, .md files unchanged |

## Recommended approach

### 1. Background runs (`gui.py`)

- **Job registry** shared across reruns and browser tabs:
  `@st.cache_resource def jobs(): return {}` → `{str(out): {"proc", "log", "kind", "text"}}`.
- `start_job(out, args, kind, text="")`: `subprocess.Popen` of `studio.py` (same command as now,
  `PYTHONUNBUFFERED=1`), stdout+stderr → `out/run.log` (file handle, not a pipe), returns
  immediately. One job per lecture; Build/chat for that lecture are disabled while it runs,
  other lectures stay usable.
- **Progress panel** `@st.fragment(run_every=2)`: shows kind, elapsed time and the last ~15
  lines of `run.log`. When `proc.poll()` is not None and the job isn't handled yet: mark it
  handled, write the chat reply (see below), then `st.rerun(scope="app")` to redraw results.
- Replace the blocking `run_studio()` calls in the Build and chat handlers with `start_job()`.
- **Chat history on disk**: `out/chat.json` (list of `{role, text}`) instead of
  `st.session_state`, so the reply can be written by the poller after the run and history
  survives reloads. Reuse `round_summary(out)` for the reply; on failure, last log lines.

### 2. Partial results while running

- Content, Quiz, Sources tabs render from `out/content.json`, which `studio.py` writes in step
  1 before any slide round, so they appear as soon as research is done.
- Slides tab: `current_deck(out)` = latest `round-N/deck.pptx` while a job runs (caption
  "Round N, still running"), else `final/deck.pptx`. Wrap `Presentation(deck)` /
  `preview.export_pngs` in try/except → "Deck is being written, try again in a moment".
  `export_pngs` already caches per folder (`round-N/preview/`).
- Review tab: `final/report.md` when idle; while running, per-round counts from
  `round-*/review.json`.

### 3. Lecture library and Files tab

- Sidebar top: `selectbox` "Lecture" = "➕ New lecture" + every `outputs/*` folder with a
  `content.json` (label: its `live_topic`/`topic` + folder name, ⏳ if a job is running),
  newest first. "New lecture" shows the Topic box + Build; picking an existing lecture shows
  it read-only (Build becomes "Rebuild"; generator/rounds/mock still apply).
- New **Files** tab: list `out` recursively (skip `preview/`) grouped by `final/`, `round-N/`,
  root; pick one → `.md` rendered, `.json` via `st.json`, `.pptx` via the slide viewer,
  `.log`/`.py` via `st.code`; each with a download button. Plus "Open folder"
  (`os.startfile(out)`, Windows) for the local demo.

### 4. Clickable references

- **Sources tab**: `st.dataframe` of `content["sources"]` with
  `url` as `LinkColumn`, plus `primary`, `url_status`; below it, Google Search pages
  (`content["search_results"]`) as Markdown links.
- **Claims table** (`show_content`): add a `link` `LinkColumn` (source URL by `source_id`).
- **Quiz tab**: render from `content["quiz"]`: question, options, answer, explanation and
  `Source: [S1 · title](url)`. Flag doubtful questions using the final round's `review.json`
  — move the flag logic out of `studio.finalize()` into a helper
  `studio.flagged_quiz(quiz, issues)` and reuse it in both places.

## Files to change

- `gui.py` — job registry, poller fragment, lecture picker, Files tab, tab renderers from
  `content.json`, `current_deck()`, chat on disk.
- `studio.py` — extract `flagged_quiz()` (no behaviour change).
- `README.md` — GUI section: background runs, lecture picker, Files tab.
- Reused as is: `preview.export_pngs`, `studio.slide_info`, `build_deck.slugify`,
  `round_summary` (gui.py).

## Verification

1. `uv run streamlit run gui.py` (restart after code changes).
2. Mock build of "demo gui": page stays interactive; progress panel updates; switch to
   "Intro to RAG" in the picker and browse its tabs during the run; back on "demo gui", tabs
   fill in and the panel turns into "done" without reload.
3. Slow run to see partials: `--generator claude` with Mock content ticked (no Gemini) →
   Content/Quiz/Sources visible at once, Slides shows round 1 when its deck lands.
4. Chat feedback during idle → reply appears after the round; reload the page → history kept
   (`chat.json`). Build/chat disabled for that lecture while running.
5. Links: Sources/claims/quiz URLs open in a new tab.
6. Files tab: open `report.md`, `round-1/brief.md`, `generator.log`, a round deck; downloads work.
7. `AppTest` smoke test (as in step 4 of the previous plan) to check no exceptions on the
   picker's "New lecture" and an existing lecture.
