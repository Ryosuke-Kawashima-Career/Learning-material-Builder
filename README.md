# Learning Material Builder

Turns a lecture topic into an **editable PowerPoint draft** built on a slide template. On each run it:

1. **Researches** the topic with Gemini and Google Search, preferring primary sources (papers, official docs, specs).
2. **Checks** that every cited URL loads, and **fact-checks** every claim against its source.
3. **Fills** the template's slides with the content, putting the citations and fact-check results in the speaker notes.

The instructor then reviews and edits the deck. Claims that need a human check are marked `[CHECK]`.

## Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (it installs Python for you)
- A Gemini API key: get one at <https://aistudio.google.com/apikey>
- The slide template at `templates/lecture_slides_template.pptx`. It isn't stored in git, so copy it there if it's missing.
- Windows, macOS or Linux. PowerPoint, Google Slides or LibreOffice to open the result.

## Setup

```powershell
uv sync
```

```powershell
Copy-Item .env.example .env
```

Then open `.env` and set `GEMINI_API_KEY`. On macOS/Linux use `cp .env.example .env`.

## Generate the decks

The same command works for any topic. These are the two topics used for testing:

```powershell
uv run build_deck.py --topic "Intro to RAG"
```

```powershell
uv run build_deck.py --topic "WebAssembly basics"
```

Each run takes about 1–2 minutes and prints its progress:

```text
[1/4] Researching 'Intro to RAG' with gemini-3.5-flash + Google Search ...
      8 pages found
[2/4] Writing slide content ...
[3/4] Checking 6 source URLs ...
[4/4] Fact-checking 11 claims with Google Search ...
Wrote outputs\intro-to-rag\deck.pptx
Wrote outputs\intro-to-rag\sources.md
```

Results go to `outputs/<topic>/`:

| File | What it is |
| :--- | :--- |
| `deck.pptx` | The editable 9-slide deck. Each slide's speaker notes list its claims, sources and fact-check status. |
| `sources.md` | Every source (primary or not, URL check result), every claim with its status (`verified` / `partially_verified` / `unverified`) and a note, and all pages Google Search found. |
| `content.json` | All generated data, including the raw research notes. |

Gemini's output varies between runs, so regenerating gives a different (but similarly structured) deck.

## Options

| Option | Meaning |
| :--- | :--- |
| `--topic "..."` | Lecture topic (required). |
| `--out DIR` | Output folder (default: `outputs/<topic>`). |
| `--model NAME` | Gemini model (default: `gemini-3.5-flash`, or `GEMINI_MODEL` from `.env`). It must support Google Search grounding. |
| `--mock` | Build a deck from `sample_content.json` with no API calls and no key. Use it to check the setup. |

Quick setup check, which needs no API key:

```powershell
uv run build_deck.py --topic "Intro to RAG" --mock --out outputs/mock
```

## How the deck is built

The template's 14 sample slides keep their design on the slides themselves, so the script fills a fixed set of them in place and deletes the rest:

| Deck slide | Template slide | Content |
| :--- | :--- | :--- |
| 1 | 1 | Cover |
| 2 | 2 | Agenda (filled in from the slide titles) |
| 3 | 4 | Introduction |
| 4 | 5 | Four key points |
| 5 | 6 | Five details plus a "key idea" box |
| 6 | 7 | Why it matters |
| 7 | 9 | Two-column comparison |
| 8 | 13 | Summary |
| 9 | 14 | Q&A (full reference list in the speaker notes) |

The template's text boxes are small, so every text field has a length limit (`LIMITS` in `build_deck.py`). When Gemini writes something too long, the script asks it to shorten that text.

## Limitations

- The fact-check is done by Gemini with Google Search. The script checks that each cited URL loads, but doesn't compare the claim with the page text. Always review claims marked `[CHECK]`.
- The slide structure is fixed (9 slides). Diagrams and reference-file input aren't supported yet.
- Length limits count characters, so a title made of very wide letters can still wrap. Fix it in PowerPoint if that happens.
