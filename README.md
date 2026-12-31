# Learning Material Builder

Makes **reliable lecture material**: an editable PowerPoint deck plus a follow-up quiz, where every fact and every quiz answer comes from a checked source.

The work is split:

| Job | Who does it |
| :--- | :--- |
| Research, sources, fact-check, quiz | **This app** (Gemini with Google Search) |
| Writing and designing the slides | **An external AI coding tool** run from the command line: Claude Code (`claude`), Codex (`codex`) or Gemini CLI (`gemini`) |
| Checking the deck and asking for fixes | **This app**: it reviews each deck and sends the problems back to the tool, for a few rounds |

```text
topic ─► research + fact-check ─► quiz ─► brief.md ─► AI tool writes deck.pptx ─► review ─► problems? ─► feedback.md ─► AI tool fixes the deck ─► ...
```

## Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (it installs Python for you)
- A Gemini API key: get one at <https://aistudio.google.com/apikey>
- The slide template at `templates/lecture_slides_template.pptx`. It isn't stored in git, so copy it there if it's missing.
- At least one AI coding tool, signed in:
  - **Claude Code**: run `claude` once and sign in. Fastest in testing (about 3 min per deck).
  - **Codex**: run `codex` once and sign in; the model in `~/.codex/config.toml` must be one your account can use.
  - **Gemini CLI**: run `gemini`, then `/auth`, and choose the Gemini API key. Google no longer supports its personal Google-account sign-in.
- Windows, macOS or Linux. PowerPoint, Google Slides or LibreOffice to open the result.

## Setup

```powershell
uv sync
```

```powershell
Copy-Item .env.example .env
```

Then open `.env` and set `GEMINI_API_KEY`. On macOS/Linux use `cp .env.example .env`.

Quick check that needs no API key and no AI tool (a few seconds):

```powershell
uv run studio.py --topic "Intro to RAG" --mock --generator mock --out outputs/demo-mock
```

## Make a deck and quiz

```powershell
uv run studio.py --topic "Intro to RAG" --generator claude
```

Use `--generator codex` or `--generator gemini` for the other tools. A run with Claude takes about 4 minutes and prints its progress:

```text
[1/4] Researching 'Intro to RAG' with gemini-3.5-flash + Google Search ...
[2/4] Writing slide content ...
[3/4] Checking 5 source URLs ...
[4/4] Fact-checking 8 claims with Google Search ...
[1b] Writing the quiz from 7 verified claims ...
[1] Content pack: 8 usable claims, 5 quiz questions
[2] Round 1: generating with claude ...
[3] Round 1: checking slide content against the verified facts ...
[3] Round 1: 0 issues, 0 high
[5] Final deck from round 1: outputs\intro-to-rag\final
```

Running the same topic again reuses the saved research (`content.json`) and skips about 1.5 minutes. Add `--fresh` to research it again.

### Results

`outputs/<topic>/final/`:

| File | What it is |
| :--- | :--- |
| `deck.pptx` | The editable deck: content slides with a `[S#]` source marker after each fact, one slide per quiz question (answers only in the speaker notes), and a References slide. |
| `quiz.md` | The quiz for students, then an answer key with an explanation and source for each answer. Doubtful questions are marked `[CHECK]`. |
| `sources.md` | Every source, every claim with its fact-check status, and all pages Google Search found. |
| `report.md` | Issues found in each round, and those still open in the final deck. |

`outputs/<topic>/round-N/` keeps each round's files: `brief.md` (what the tool was asked to do), the tool's `make_deck.py` and `generator.log`, `review.json`, and from round 2 on `feedback.md` and `previous.pptx`.

### What the review checks

- **Facts:** Gemini compares every factual statement on the slides with the verified facts. Statements that aren't in them, or that contradict them, are sent back to be fixed.
- **Sources:** each content slide has `[S#]` markers, every marker is a known source, and the last slide lists all cited sources.
- **Quiz:** every question is on a slide, copied exactly; answers aren't shown on the slide; each answer is in the speaker notes. Gemini also checks that each answer follows from its fact and that only one answer is right.
- **Layout:** 8–12 content slides, text that's too long for its box or runs off the slide, more than 2 fonts, leftover placeholder text.

A round passes when no high-severity issue is left. Otherwise the problems go to the tool as `feedback.md` for the next round. The final deck is the round with the fewest high-severity issues.

### Options

| Option | Meaning |
| :--- | :--- |
| `--topic "..."` | Lecture topic (required). |
| `--generator NAME` | Who writes the slides: `claude`, `codex`, `gemini`, or `mock` (the old fixed-template builder; no AI tool needed). |
| `--rounds N` | Maximum write/review rounds (default 2). |
| `--out DIR` | Output folder (default: `outputs/<topic>`). Use different folders to compare tools. |
| `--model NAME` | Gemini model for research and checks (default: `gemini-3.5-flash`, or `GEMINI_MODEL` from `.env`). It must support Google Search grounding. |
| `--fresh` | Redo research and the quiz even if `content.json` exists. |
| `--timeout SEC` | Time one tool round may take (default 900). |
| `--mock` | Use the hand-written `sample_content.json` and `sample_quiz.json` and make no Gemini calls. The topic is then always "Intro to RAG". |
| `--feedback "..."` | Your own feedback on a finished build: runs one more round on the final deck, with your text at the top of `feedback.md`. The new deck becomes the final one. |

## Use it in the browser (GUI)

```powershell
uv run streamlit run gui.py
```

It opens at <http://localhost:8501>.

- **Lecture picker** (top of the sidebar): every lecture in `outputs/`, newest first, including ones built from the command line. Pick **➕ New lecture**, enter a topic and press **Build**, or pick an existing lecture to view it (**Rebuild** runs it again with the current options).
- **Runs happen in the background.** A progress box shows the latest log lines, and the rest of the page stays usable: you can switch to other lectures while one is running (marked ⏳). Results appear as soon as they exist: content, quiz and sources right after research, and each round's deck when that round is reviewed.

The tabs show:

- **Slides**: each slide as an image (with speaker notes) and a button to download the deck. The images are made by Microsoft PowerPoint, so they need Windows with PowerPoint installed; without it, the tab shows each slide's text instead.
- **Content**: the generated sections and a table of claims with their fact-check status and a link to each source.
- **Quiz**: each question with its options; open "Answer and source" for the answer, explanation and a link to the source. Questions the checker doubts are marked.
- **Sources**: every source as a clickable link, with its URL check, and the pages Google Search found.
- **Review**: `report.md`, or the issues per finished round while a run is going.
- **Files**: every file of the lecture (`final/`, each `round-N/`, logs). Pick one to read it or open a deck, download it, or press **Open folder** to open it in Explorer.

Type feedback in the chat box at the bottom, such as "Make slide 4 shorter". Each message runs one more round (`studio.py --feedback`) in the background with the generator chosen in the sidebar; the reply and the new deck appear when it's done. The conversation is saved in `outputs/<topic>/chat.json`. The `mock` generator only reacts to feedback about the quiz or the References slide; use `claude` or `codex` for real changes.

The GUI runs `studio.py` as a separate process (its output goes to `outputs/<topic>/run.log`) and reads the files it writes, so the GUI and the command line give the same results.

## Tests

```powershell
uv run python scripts/check.py
```

This checks the spec folders in `dev/specs/`, then runs the tests in `tests/` and the deck review cases in `evals/`. It makes no API calls and needs no AI tool. Without the slide template, the checks that need it are skipped. The GUI and real Gemini answers aren't covered.

## Limitations

- The fact-check is done by Gemini with Google Search. Each cited URL is checked to load, but the claim isn't compared with the page text. Review anything marked `[CHECK]`.
- The layout checks work on text and box sizes, not on how the slide looks. Small text spills and slides with lots of empty space can get through, so look through the deck before using it.
- The AI tools run with permission to write files and run `uv` in their round folder. Codex runs in its sandbox with no network access, so it relies on `python-pptx` already being in the uv cache. Running any of the `uv run` commands above puts it there.

## The first version: `build_deck.py`

`build_deck.py` is the original pipeline. It fills a fixed set of 9 template slides with researched content itself, with no outside AI tool and no quiz. It still works, and `studio.py` reuses its research code:

```powershell
uv run build_deck.py --topic "Intro to RAG"
```

Add `--mock` to build from `sample_content.json` with no API calls. Results go to `outputs/<topic>/`: `deck.pptx`, `sources.md` and `content.json`. If you use the same topic with `studio.py`, give one of them a different `--out` folder, because `studio.py` reads a `content.json` it finds there only when that file came from `studio.py`.
