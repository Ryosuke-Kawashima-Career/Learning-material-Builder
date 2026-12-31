# Architecture

Four Python scripts in the repository root share data through files. There is no server or database.

```text
teacher ──► gui.py ──subprocess──► studio.py ──► build_deck.py ──► Gemini API + Google Search
   │          │                       │  └──subprocess──► claude / codex / gemini CLI
   └──CLI─────┼───────────────────────┘                         │
              │                       ▼                         ▼
              ├──reads──────► outputs/<topic>/ ◄────────── round-N/deck.pptx
              └──► preview.py ──► PowerPoint (Windows)
```

| Script | Responsibility | Spec |
| :--- | :--- | :--- |
| `build_deck.py` | Research, URL check, fact-check, template deck. Holds the shared Gemini helper `ask()`. Also runs on its own. | [001](../../specs/001-verified-content-deck/design.md) |
| `studio.py` | Quiz, brief, generator adapters, review, rounds, final pick, teacher feedback. Imports `build_deck` as `v1`. | [002](../../specs/002-slide-studio/design.md) |
| `gui.py` | Streamlit page. Starts `studio.py` in the background and shows its files. | [003](../../specs/003-studio-gui/design.md) |
| `preview.py` | Exports slides to PNG through PowerPoint and caches them. | 003 |

## One build

1. Research, URL check and fact-check produce the content.
2. Gemini writes the quiz from verified claims, and code checks it.
3. `content.json`, `brief.md` and `quiz.md` are written.
4. The generator writes `deck.pptx` in `round-N/`.
5. Code rules review the deck. If Gemini is in use, it also checks slide statements against the facts.
6. If `high` issues remain and rounds are left, `feedback.md` and `previous.pptx` go into the next round.
7. The best round is copied to `final/` with the quiz, sources and report.

## Known couplings

These make the code hard to split. The [service API draft](../../specs/004-service-apis/design.md) proposes a fix for each.

- Section names, list lengths and text limits follow one template (`DECK`, `sample_content.json`, `LIMITS`).
- Claim ids come from slide order (`claims_of()`), and claims live inside sections as `citations`.
- Doubtful quiz questions are found by parsing message text such as `Q1:` (`flagged_quiz()`).
- Files hold the workflow state, and the GUI's job list lives in the Streamlit process.

## Slide template facts

- The template has 14 sample slides, all on the `Blank` layout. The design is on the slides, not in layouts.
- `build_deck.py` fills shapes by name (such as `TextBox 5`), so renaming a shape in the template breaks it.
- Titles longer than 2 short lines run into the decorative bars.
- Decorative shapes in groups have empty text frames, so the review only reports empty real text boxes.
- The date box hangs about 5% past the right edge while its text is inside, so the off-slide check measures the text.
