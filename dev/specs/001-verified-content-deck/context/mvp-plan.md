> **Historical record**, copied from `dev_old/plans/mvp_implementation_plan.md`. Paths and status are as they were when written. The files one level up are current.

# Mockup Implementation Plan: Learning Material Builder

## 1. Goal

Build a **working mockup as fast as possible**: one CLI command that takes a lecture topic and produces an editable `.pptx` styled with [lecture_slides_template.pptx](../../../../templates/lecture_slides_template.pptx), with researched and fact-checked content plus a list of the sources it used.

Keep it simple. Polish, a web UI, diagram rendering, and reference-file ingestion come **after** the mockup works.

---

## 2. Tech Stack (minimal)

| Purpose | Library |
| :--- | :--- |
| Environment | `uv` |
| Research + fact-check | `google-genai` (Gemini with Google Search grounding) |
| Slides | `python-pptx` |
| Config | `python-dotenv` (`GEMINI_API_KEY` in `.env`) |
| URL checks | `httpx` (resolve Google redirect links, check cited URLs load) |

No Typer, Pydantic, MarkItDown, Mermaid, or matplotlib for the mockup. Plain `argparse` and `json` are enough. Default model: `gemini-3.5-flash` (override with `--model` or `GEMINI_MODEL`). `gemini-2.5-flash` rejects Search grounding on this key.

---

## 3. Files

```text
Learning-material-Builder/
├── pyproject.toml / uv.lock
├── .env                      # GEMINI_API_KEY (not committed)
├── README.md                 # How to regenerate
├── templates/lecture_slides_template.pptx
├── build_deck.py             # The whole pipeline (single script)
├── sample_content.json       # Hard-coded content for --mock mode
└── outputs/<topic>/          # deck.pptx + sources.md + content.json
```

---

## 4. Pipeline (one script)

```text
topic ──► 1. Research notes ──► 2. Slide JSON ──► 3. URL check ──► 4. Fact-check ──► Fill template ──► deck.pptx + sources.md
          (Gemini + Search)     (Gemini)          (httpx)          (Gemini + Search)
```

1. **Research notes**: a Gemini call with Google Search grounding writes about 600 words of notes, preferring primary sources (papers, official docs, specs) and naming a source after each fact. The pages Google Search returned are saved, with their redirect links resolved to real URLs. If Gemini answers without searching, the call is retried. *Learned in Step 2: when one prompt asked for search and JSON together, the model often skipped the search, so research and formatting are separate calls.*
2. **Slide JSON**: a second call, without tools, turns the notes and search pages into JSON with the same keys as `sample_content.json`. It is given an empty skeleton of that file, not the filled example, because otherwise it copies the example. Each section lists its claims with a `source_id`. Fixed labels (presenter, organization, date, the "Summary" and "Q&A" titles) are set by code. A per-field `LIMITS` table writes the length rules into the prompt; any text that is still too long goes to one extra "shorten these" call.
3. **URL check**: each cited URL is fetched and marked `ok`, `blocked` (exists but refuses bots) or `broken`.
4. **Fact-check**: a grounded Gemini call checks every claim against its cited source and marks it `verified`, `partially_verified` or `unverified`, with a short note. Claims with no source or a broken URL become `unverified`.
5. **Fill the template** (see below). Every claim that isn't fully verified gets a `[CHECK]` tag in the speaker notes. `sources.md` lists the sources, every claim with its status and note, and all pages found by search. `content.json` keeps the full data, including the research notes.

### Fixed slide structure (no slide cloning)

The template has 14 sample slides, all on the `Blank` layout, so the design lives on the slides themselves. Rather than cloning slides, the script **reuses the template slides in place**:

| Deck slide | Template slide | Content |
| :--- | :--- | :--- |
| Cover | 1 | Title (≤2 short lines), presenter, date |
| Agenda | 2 | Auto-filled from slide titles (unused rows removed) |
| Intro | 4 | Title, subtitle, paragraph |
| Key points | 5 | Title + 4 numbered points |
| Details | 6 | Title + 5 bullets + "key idea" callout |
| Why it matters | 7 | Title + paragraph |
| Comparison | 9 | Two columns |
| Summary | 13 | 3 short takeaways |
| Closing | 14 | Q&A; the full reference list goes in the speaker notes |

Every other template slide is deleted. Text replacement writes into the first run of each paragraph, which keeps its font and style, and clears the rest of the runs. Shapes are found by name (e.g. `TextBox 5`), including shapes inside groups.

**Text limits (learned by rendering decks):** titles must be at most 2 short lines, because wrapped titles run into the decorative bars. Gemini doesn't reliably follow length rules in the prompt, so the code checks every field against `LIMITS` in `build_deck.py` and asks for a rewrite when one is too long. Limits are in characters, and wide letters (W, M) take more room, so they are set conservatively.

---

## 5. Steps

### Step 1: Mockup with no API calls ✅ done
- `uv init`, `uv add python-pptx google-genai python-dotenv`.
- Write a quick throwaway snippet that prints every text shape on each template slide (slide number, shape index, current text). Use the output to pick which shapes to fill.
- Write `sample_content.json` by hand and implement step 3 (fill the template).
- Run: `uv run build_deck.py --topic "Intro to RAG" --mock`
- **Done when:** `outputs/intro-to-rag/deck.pptx` opens in PowerPoint, looks like the template, and the text can be edited.

### Step 2: Add Gemini research and fact-check ✅ done
- Implement the research and fact-check calls so they produce the same JSON shape as `sample_content.json`.
- Run: `uv run build_deck.py --topic "Intro to RAG"` (about 1.5 minutes)
- **Done when:** the deck is built from live research, and `sources.md` lists real URLs with a fact-check status for each claim.
- Both topics (`"Intro to RAG"` and `"WebAssembly basics"`) already run with this command. Step 3 only needs the README.

### Step 3: Second topic + README ✅ done
- Run the same command on a second topic (`"WebAssembly basics"`).
- Write the README: `uv sync`, create `.env` from `.env.example`, run the two commands.
- **Done when:** both decks are generated by following only the README. *(Tested in a fresh copy that had only the repo files plus the template and `.env`.)*
- Note: `templates/` is in `.gitignore`, so a clone must get the template separately. The README says so.

---

## 6. Acceptance Criteria Check

| Requirement ([specs](original-request.md)) | How the mockup meets it |
| :--- | :--- |
| End-to-end research → `.pptx` | A single `build_deck.py` command |
| Two topics, same mechanism | Same command, different `--topic` (Step 3) |
| Primary sources, citations recorded and verified | Grounded research + fact-check call → `sources.md` and speaker notes |
| Editable slides from the template | Template slides filled in place with python-pptx |
| Regenerate via README | Step 3 |

---

## 7. Later (after the mockup)

- Reference file input (`--refs`, via MarkItDown)
- Diagrams (Mermaid/matplotlib) on template slide 8
- Variable slide count (cloning slides)
- Fact-checking against the fetched page text (today the URL is only checked to load, and the claim is checked by a grounded Gemini call)
- Measuring text width instead of counting characters
- A Streamlit UI
