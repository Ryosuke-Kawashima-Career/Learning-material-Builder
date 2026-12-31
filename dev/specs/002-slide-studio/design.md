# design

## Interfaces and data flow

The README lists all options. Main form: `uv run studio.py --topic "..." --generator claude [--rounds N]`

| Step | Functions |
| :--- | :--- |
| Content and quiz | `build_deck.research()`, `make_quiz()`, `check_quiz()`, `write_brief()` |
| Generate | `run_cli()` with the `GENERATORS` commands, or `mock_generate()` |
| Review | `review()` for code rules, `content_check()` for Gemini |
| Feedback and rounds | `write_feedback()`, `run_round()` |
| Finish | `finalize()`, `write_report()` |
| Teacher feedback | `revise()` |

Each external tool runs with its working folder set to `round-N/` and follows a short prompt: read the brief (and feedback), write `make_deck.py`, and run it to create `deck.pptx`.

Mock content makes no Gemini calls, so `--mock` also skips the content check. File layouts are in [database.md](../../context/technical/database.md).

## Failure modes

| Failure | Behavior |
| :--- | :--- |
| Tool missing, failing or over `--timeout` (default 900 s) | Recorded as the round's error |
| No deck or a broken deck | `high` issue. With no deck and an error, the loop stops. |
| Tool adds its own facts | Content check reports `unsupported`; feedback asks for removal |
| A later round is worse | The round with the fewest `high` issues is used |
| Quiz question fails its checks | Dropped and requested once more |
| Quiz still invalid | Stop before generating slides |
| Teacher feedback before a finished build | Stop with a message |

## Review tuning
- "No citation" applies only to slides with a line of at least 60 characters, and skips the first two slides, the last slide and quiz slides.
- A question with more than 60% similarity still counts as its quiz slide, so one reworded question doesn't cause false reports about slide count or citations.
- Overflow is estimated from font size and box size, with slack, so small spills are missed.

## Alternatives and rollout
See [ADR-001](../../decisions/ADR-001-external-slide-generators.md) and [ADR-003](../../decisions/ADR-003-review-from-pptx-structure.md).
