> **Historical record**, copied from `dev_old/plans/source_content_implementation_plan.md`. Paths and status are as they were when written. The files one level up are current.

# Mockup v2 Implementation Plan: Verified Content + External Slide Generators

Idea: [source_content_generation.md](idea.md)

## 1. Goal

Change who does what:

| Job | v1 (`build_deck.py`) | v2 |
| :--- | :--- | :--- |
| Research + sources + fact-check | This app (Gemini + Search) | **This app** (kept, it's the core value) |
| Follow-up quiz (questions + answers) | none | **This app**: every question is built from a verified claim and keeps its source |
| Slide writing + design | This app (fills template) | **External LLM CLI**: `claude`, `gemini`, `codex` |
| Quality control | `[CHECK]` tags only | **This app reviews the deck and sends feedback back** to the CLI, for a few rounds |

The fastest working mockup is one command:

```powershell
uv run studio.py --topic "Intro to RAG" --generator claude --rounds 2
```

It produces `outputs/intro-to-rag/final/deck.pptx` (with quiz slides near the end), `quiz.md` (questions for students, with an answer key and sources), `sources.md` and `report.md` (what the reviewer found in each round and what is still open).

Quizzes are "content", so this app writes and checks them, the same as facts. The external CLI only lays the quiz out on slides; it must not change the questions or answers.

All three CLIs (`claude`, `gemini`, `codex`) are already installed on this machine. LibreOffice is not, so the mockup reviews slide **text and shape geometry**, not rendered images.

---

## 2. Pipeline

```text
topic ─► 1. Content pack ─► 1b. Quiz ─► 2. Generate ─► 3. Review ─► issues? ─yes─► 4. Feedback ─► 2. Generate (next round)
         (reuse v1         (Gemini,     (external CLI   (this app)      │                (feedback.md)
          research)         from claims) writes deck)                   no / max rounds
                                                           ▼
                                                      final/ + report.md
```

### 1. Content pack (reuse, almost no new code)
- Call `research()` from `build_deck.py` (import it, don't copy it). It already returns sections, claims with `source_id`, URL status and fact-check status.
- Keep only `verified` and `partially_verified` claims. Write `brief.md`:
  - the topic and audience,
  - the facts as a numbered list, each with its source id (`[S3]`),
  - the source list (id, title, URL),
  - the quiz (see 1b), copied word for word,
  - **rules**: use only these facts; put `[S#]` after each fact on the slide; quiz slides come right before the last slide, with questions on the slide and answers + explanations only in the speaker notes; last slide is "References"; 8–12 content slides plus the quiz slides; base the design on `template.pptx` in the folder; the deck must be editable `.pptx`.
- `--mock` loads `sample_content.json` instead, so nothing calls Gemini.

### 1b. Quiz (one Gemini call + plain-code checks)
- One Gemini call, no tools, JSON out. Input: only the verified claims. Output: **5 questions**, 3 multiple choice (4 options) and 2 short answer, each `{id, type, question, options, answer, explanation, claim_id, source_id}`.
- Checks in code; a question that fails is dropped and asked for again once:
  - `claim_id` exists and that claim is `verified` (not `partially_verified`),
  - multiple choice: exactly 4 different options, and `answer` is one of them,
  - no two questions use the same claim.
- The content check in step 3 also confirms that each answer follows from its claim (no second call needed).
- Saved in `content.json` under `quiz`, and as `quiz.md`: questions first for students, then an answer key with the explanation and source for each answer.
- `--mock`: a hand-written quiz in `sample_quiz.json`. *(Not inside `sample_content.json`: v1 uses that file as the shape Gemini must return, so a `quiz` key there would break `build_deck.py` live mode.)*
- Claim ids (`C1`, `C2`, ...) are given in slide order by `claims_of()` in `studio.py`; v1 claims have no ids.

### 2. Generate (one adapter function)
Each round runs in its own folder `outputs/<topic>/round-N/`, which holds `brief.md`, `template.pptx`, and from round 2 on `previous.pptx` and `feedback.md`. The CLI is run with `cwd` set to that folder and must write `deck.pptx` there.

```python
GENERATORS = {
    "claude": ["claude", "-p", PROMPT, "--permission-mode", "acceptEdits",
               "--allowedTools", "Bash(uv:*),Bash(python:*),Read,Write,Edit"],
    "gemini": ["gemini", "-p", PROMPT, "--yolo"],
    "codex":  ["codex", "exec", "-s", "workspace-write", "--skip-git-repo-check", PROMPT],
               # codex-cli 0.154 has no --full-auto; `exec` already runs with approval "never"
    "mock":   None,   # calls build_deck.build_pptx(), for testing with no CLI
}
```

`PROMPT` is short: "Read brief.md (and feedback.md if present). Write a python-pptx script `make_deck.py` and run it with `uv run --with python-pptx make_deck.py` to create deck.pptx." Asking for a script (instead of letting the CLI pick any method) keeps the output editable and makes every round reproducible. Run with `subprocess.run(..., timeout=600)`, save stdout/stderr to `round-N/generator.log`. If `deck.pptx` is missing, that round fails and the reviewer reports it.

### 3. Review (the new core of the app)
Read `deck.pptx` with python-pptx and produce `review.json`: a list of issues `{slide, kind, severity, message}`.

**Deterministic checks (no API, fast):**
| Check | Rule |
| :--- | :--- |
| Slide count | 8–12 |
| Text overflow | characters per text box vs. box area × font size (same idea as v1 `LIMITS`, but computed from geometry) |
| Off-slide shapes | shape extends past the slide edge |
| Fonts | more than 2 font families in the deck |
| Citations | content slide has a fact but no `[S#]` marker; a `[S#]` that isn't in the source list |
| References slide | last slide lists every cited source |
| Empty / leftover | empty text boxes, placeholder text like "Click to add" or "Lorem" |
| Quiz present | every quiz question appears on a slide (text match, ignoring case and spacing) |
| Quiz unchanged | question and options on the slide match `quiz` in `content.json`; `high` if they were reworded |
| Answers hidden | the answer of a short-answer question, or a marked "correct" option, doesn't appear in the slide text; it is in the speaker notes |

**Content check (one Gemini call, no search needed):** give Gemini the slide texts, the quiz and the content pack. For each sentence on a slide it returns `supported` (with claim id), `unsupported` (not in the pack) or `contradicts`. For each quiz question it says whether the answer follows from its claim and whether another option could also be right. It also lists important verified claims that no slide covers. `unsupported`, `contradicts` and a wrong or ambiguous quiz answer are `high` severity.

A round **passes** when there are no `high` issues.

### 4. Feedback
Turn `review.json` into `feedback.md`: grouped by slide, one line per issue, with the exact fix ("Slide 4: remove 'RAG was invented in 2015', it isn't in the facts. Use fact 7 [S2] instead."). Copy the deck to the next round folder as `previous.pptx` and run the generator again. Stop when a round passes or after `--rounds` (default 2).

### 5. Output
- `final/deck.pptx`: the last round that has the fewest `high` issues (not always the last round).
- `final/sources.md`: reuse `write_sources_md()` from v1.
- `final/quiz.md`: the student quiz and the answer key. A question the content check marked wrong or ambiguous gets a `[CHECK]` tag.
- `final/report.md`: per round, issue counts by kind, and the issues still open in the final deck.

---

## 3. Files

```text
├── build_deck.py        # v1, unchanged; studio.py imports research(), build_pptx(), write_sources_md()
├── studio.py            # NEW: content pack → generate → review → feedback loop (single script)
├── sample_content.json  # used by --mock (unchanged)
├── sample_quiz.json     # NEW: hand-written quiz for --mock
└── outputs/<topic>/
    ├── content.json, brief.md, quiz.md
    ├── round-1/ brief.md, template.pptx, make_deck.py, deck.pptx, generator.log, review.json
    ├── round-2/ ... + previous.pptx, feedback.md
    └── final/   deck.pptx, quiz.md, sources.md, report.md
```

One new script, no new dependencies (`python-pptx`, `google-genai`, `httpx` are already in `pyproject.toml`).

---

## 4. Steps (fastest order, each one runnable)

### Step 0: Check the CLIs run headless (~15 min)
- In a temp folder, ask each CLI: "write hello.txt containing hi". Confirm the flags in `GENERATORS` work, nothing waits for a prompt, and note how long each takes.
- **Done when:** all three write the file without input. Drop any CLI that can't, and note why.

**Results (2026-11-28): ⚠️ blocked by accounts, not by flags.** Test: write `hello.txt`, then run `uv run --with python-pptx ...`. Every CLI stopped at sign-in within 10 s, before doing anything:

| CLI | Version | Result | What the user has to do |
| :--- | :--- | :--- | :--- |
| `claude` | 2.1.325 | `OAuth session expired and could not be refreshed` | Run `claude` in a terminal and sign in again (`/login`) |
| `gemini` | 0.42.0 | `IneligibleTierError`: Google no longer supports this client for "Gemini Code Assist for individuals". Setting `GEMINI_API_KEY` alone doesn't help, because the CLI's settings choose the Google sign-in | Switch the Gemini CLI's sign-in to "Gemini API key" (in `gemini`, run `/auth`), or drop this CLI |
| `codex` | 0.154.0 | The configured model `gpt-6.2-sol` (and `gpt-6.1-sol` passed with `-m`) is not available for this ChatGPT account | Set `model` in `~/.codex/config.toml` to a model this account can use (`codex` in a terminal shows the list), or run `codex login` again |

Flags confirmed from `--help`: `claude -p ... --permission-mode acceptEdits --allowedTools ...`, `gemini -p ... --yolo`, and `codex exec -s workspace-write --skip-git-repo-check` (updated in `GENERATORS` above). Still to check once sign-in works: whether `uv` can download `python-pptx` inside Codex's `workspace-write` sandbox, which blocks network access by default. If it can't, install it in the round folder first, or pass `-c sandbox_workspace_write.network_access=true`.

**Re-checked after Step 1 (2026-11-28): no change.** `claude auth status` says `loggedIn: false`. `codex login status` says logged in with ChatGPT, but the configured model is still rejected. The Gemini CLI still uses `oauth-personal`. The same test fails the same way for all three.

**Re-checked after the user fixed the sign-ins (2026-11-28): ✅ Claude and Codex work; Gemini CLI not set up.**

| CLI | Result | Time | Notes |
| :--- | :--- | ---: | :--- |
| `claude` | ✅ wrote `hello.txt`, ran `uv`, wrote `1.0.2` to `version.txt` | ~20 s | Needs `PowerShell(uv:*)` in `--allowedTools` as well as `Bash(uv:*)`: on Windows Claude runs commands through PowerShell, and with only the Bash rule the `uv` command was blocked. Added to `GENERATORS`. |
| `codex` | ✅ same result | ~134 s | Works with the configured `gpt-6.2-sol` now. The sandbox has no network access, so `uv` ran from cached packages. This is fine while `python-pptx` is in the uv cache; otherwise add `-c sandbox_workspace_write.network_access=true`. |
| `gemini` | not re-tested | - | The user hasn't switched it to API-key sign-in |

**Step 1 doesn't need any CLI** (it uses the `mock` generator), so it can go ahead while the sign-ins are fixed. Re-run the Step 0 test before Step 2.

### Step 1: Skeleton loop with `--mock` and `--generator mock` (~1 h) ✅ done
- `studio.py` with argparse (`--topic`, `--generator`, `--rounds`, `--mock`, `--out`; `--model` comes in Step 3).
- Content pack from `sample_content.json` + `sample_quiz.json` → `brief.md`, `quiz.md`.
- `mock` generator calls `build_pptx()`.
- Deterministic review only (quiz checks included) → `review.json`, `feedback.md`, `report.md`.
- Run: `uv run studio.py --topic "Intro to RAG" --mock --generator mock`
- **Done when:** the round folders and `final/` appear, and `report.md` lists real issues found in the v1 deck (e.g. no `[S#]` markers, quiz slides missing).

**Results (2026-11-28):**
- Round 1 (the v1 deck): 11 high issues: 5 slides with no `[S#]` marker, no References slide, 5 quiz questions missing.
- Round 2: the mock generator reads `feedback.md` and adds the quiz slides and a References slide, which leaves 5 high issues (the `[S#]` markers, which the mock doesn't add). `final/` takes round 2.
- I put problems into a copy of the deck by hand, and the reviewer caught all of them: a reworded question, an answer shown on its slide, an unknown `[S9]`, a References slide that misses it, text running off the slide, and a fixed-size box with too much text.
- Tuning learned on the template:
  - The template's decorative shapes inside groups have empty text frames, so only real text boxes count as "empty".
  - The template's date box hangs about 5% past the right edge but its text is inside, so "off slide" checks where the text ends, not where the box ends.
  - "No citation" only fires on slides with at least one sentence (60+ characters on a line), so the cover, agenda, summary and Q&A slides don't trigger it.
- `build_deck.py` still works unchanged (`--mock` re-run).

### Step 2: Real generator, Claude first (~1 h) ✅ done
- Add the `claude` adapter and the generation prompt.
- Run: `uv run studio.py --topic "Intro to RAG" --mock --generator claude --rounds 2`
- **Done when:** round 1 produces a deck from the brief with quiz slides (answers only in notes), round 2 produces a deck that fixes at least some round-1 issues, and both open in PowerPoint.

**Results (2026-11-28):**
- **Round 1 (Claude, ~3.7 min):** a 17-slide deck: title, overview, 9 topic slides, 5 quiz slides and References. The review found **0 issues**, so the loop stopped after round 1. I rendered every slide with PowerPoint to check that the clean result is real:
  - It follows the template's look (colours, side bar, dots, numbering).
  - Every fact has its `[S#]` marker.
  - Quiz questions and options are copied exactly, and the answers are only in the speaker notes.
  - References lists all 6 sources with links.
  - Only one font (Lato) is used.
  - Claude's own script also checks for overflow before saving.
- **Feedback path:** round 1 passed, so the loop never sent feedback. I tested it separately: I put 3 problems into Claude's deck (a reworded quiz question, an answer shown on its slide, a missing `[S2]`), wrote `feedback.md`, and ran Claude on it. Claude patched `previous.pptx` in ~97 s, changing only those 3 things, and the next review found 0 issues.
- **Fixes made in `studio.py`:**
  - A reworded quiz slide now still counts as a quiz slide. Before, one reworded question also caused false "too many content slides" and "no citation" reports, which would send confusing feedback.
  - Old `round-*` folders are now deleted at the start of each run. A leftover `round-2/` from an earlier run had looked like part of the new run.
- **Not caught by the checks:** the small footer text overlaps the dark side bar on some slides, and slide 4's diagram has made-up dots. The first needs a review of rendered images; the second needs the Gemini content check in Step 3.
- **Found for later:** PowerPoint is installed, so slides can be exported to PNG through COM (`Slide.Export`). This makes the image-based design review in "Later" cheap to add.
- **Windows note:** the console uses cp932. Printing slide text that contains an en dash crashes unless `PYTHONIOENCODING=utf-8` is set. `studio.py` prints only ASCII, so it isn't affected.

### Step 3: Live research, quiz generation and Gemini content check (~1.5 h) ✅ done
- Drop `--mock` to use live `research()`; add the quiz call and its code checks (1b); add the content-check call.
- Run: `uv run studio.py --topic "Intro to RAG" --generator claude`
- **Done when:** `quiz.md` has 5 questions, each tied to a verified claim and its source; `report.md` shows `unsupported` / `contradicts` / quiz-answer findings (or none) per round; the final deck has no `high` issues or lists them clearly.

**Results (2026-11-28):**
- **Live run** (`uv run studio.py --topic "Intro to RAG" --generator claude`, 4.2 min in total):
  - Research found 7 pages and 5 sources. 7 of 8 claims were fully verified.
  - The quiz call wrote 5 questions (3 multiple choice, 2 short answer), each on a different verified claim; none failed the code checks.
  - Claude made a 16-slide deck. The plain-code review and the Gemini content check both found 0 issues, so round 1 passed.
- **Content check tested on purpose:** I made 3 changes to a copy of a deck: a made-up fact ("invented by OpenAI in 2015"), a reversed fact ("BM25 outperforms DPR") and a wrong quiz answer. All 3 were caught, as `unsupported`, `contradicts` and `quiz_answer_wrong`. The check also correctly reported the fact my edit had removed as `uncovered`.
- **Design choices:**
  - Quiz problems found by the content check (wrong or ambiguous answer) get severity `app`. They are this app's own quiz problems, not the deck's, so they aren't sent to the slide writer and don't block a round. They are listed in `report.md` and tagged `[CHECK]` in `quiz.md`.
  - Research and the quiz are saved in `content.json` and reused if the topic matches (`--fresh` redoes them). This saves about 1.5 minutes per re-run.
  - `--mock` still makes no Gemini calls.
- **Seen in the rendered live deck but not caught by any check:**
  - On slide 6, the text in the third pipeline box goes past the bottom of its box. The overflow estimate allows too much slack to catch a small spill like this.
  - Most slides use only the top half and leave the rest empty.

  Both need the image-based design review in "Later" (PowerPoint is installed, so slides can be exported as images with `Slide.Export`).
- **Quiz quality:** questions are correct but some are close to restating the slide ("What advantages does RAG provide regarding hallucinations, knowledge updates, and sources?"). A difficulty level per question would help, as listed under "Later".

### Step 4: Gemini CLI and Codex adapters + README (~45 min) ✅ done
- Add the other two adapters (already sketched); run the same topic with each.
- Add a `--generator all` option only if there's time: run all three, keep the deck with the fewest issues.
- Update README with the new command.
- **Done when:** the same topic works with `--generator gemini` and `--generator codex`, by following only the README.

**Results (2026-11-28):** all three tools ran on the same live content pack ("Intro to RAG", the same `content.json` copied into each `--out` folder):

| Tool | Rounds | Round 1 | Final | Total time |
| :--- | ---: | :--- | :--- | ---: |
| `claude` | 1 | pass (0 issues) | 16 slides, 0 issues | ~4.2 min (incl. 1.5 min research) |
| `codex` | 1 | pass (0 issues) | 0 issues | ~4.1 min |
| `gemini` | 2 | 20 high: all `unsupported`, statements beyond the verified facts (e.g. "Cannot be updated without expensive retraining of weights") | round 2: 0 issues | ~21.6 min |

- **Gemini CLI** now works: the user switched its sign-in to the Gemini API key.
- **First real use of the feedback loop:** Gemini's first deck added explanations of its own on top of the facts. The content check flagged them and Gemini removed or replaced them in round 2. This is the core idea of the app working with a real outside tool.
- **New option `--timeout`** (default 900 s per round; was a fixed 600 s), because Codex and Gemini are slower than Claude.
- **README** rewritten around `studio.py`: requirements and sign-in for each tool, the main command, result files, what the review checks, the options, and limitations. `build_deck.py` is kept in a short section at the end.
- **Not tested:** following the README from a fresh clone, as was done in v1 Step 3.
- **Not done:** `--generator all`, which was optional.
- **Note:** while this step ran, another session committed `b907e7f` (Steps 2–4 code + README) and `d8c69f9` (Streamlit `gui.py` and a `--feedback` teacher mode that refactors `studio.py` into `run_round()` / `revise()`). The mock run gives the same results after that refactor. The README doesn't cover `--feedback` or the GUI yet.

Total: about half a day. Step 1 + 2 alone already demo the idea (external CLI writes slides and lays out the quiz, this app reviews and sends feedback).

---

## 5. Risks and the quick fix for each

| Risk | Quick fix |
| :--- | :--- |
| CLI asks for permission and hangs | Flags from Step 0; `timeout=600`; log and fail the round |
| CLI ignores the template | Accept it in the mockup; the review checks content and layout, not looks. Add "copy layout from template.pptx" checks later |
| CLI adds facts from its own knowledge | That's exactly what the content check catches → feedback |
| CLI rewrites quiz questions or shows answers on the slide | "Quiz unchanged" / "Answers hidden" checks → `high` → feedback |
| Quiz question has two right answers, or tests something trivial | Content check flags ambiguous answers; one claim per question; only `verified` claims |
| Rounds make the deck worse | `final/` takes the round with fewest `high` issues |
| Slow (research ~1.5 min + each round several min) | `--mock` for development; cache `content.json` and reuse it if it exists (`--fresh` to redo research) |

---

## 6. Later

- Quiz export to Google Forms / Moodle (GIFT format) / Kahoot CSV
- More question types (true/false, ordering) and a difficulty level per question
- Render slides to images (LibreOffice/PowerPoint export) and add a vision-model design review
- Run all generators in parallel and let the instructor pick
- Instructor's own notes as extra feedback (`--feedback "make slide 3 simpler"`)
- Reference files as extra sources (`--refs`)
- Streamlit UI showing each round side by side
