# design

## Interfaces and data flow

Run with `uv run streamlit run gui.py`, then open <http://localhost:8501>.

- `start_job()` starts `studio.py` and writes its output to `run.log`. Jobs are kept in a registry shared by all browser tabs.
- `progress_panel()` polls every 2 seconds and redraws the page when files or job state change.
- Tabs read `content.json`, `round-N/` and `final/`: Slides, Content, Quiz, Sources, Review and Files.
- `current_deck()` shows the newest reviewed round during a run, otherwise the final deck. A round counts as finished once `review.json` exists.
- Chat messages run `studio.py --feedback` with the generator selected in the sidebar, and are saved in `chat.json`.
- `preview.export_pngs()` caches images until the deck changes.

## Failure modes

| Failure | Behavior |
| :--- | :--- |
| PowerPoint missing or failing | Show slide text with a warning |
| Deck unreadable or still being written | Ask the user to try again |
| Run fails | Show the exit code and the end of `run.log`; a failed revision also replies in chat |
| Streamlit restarts during a run | The job is no longer tracked; its files can still appear |

With the `mock` generator, feedback changes the deck only when `feedback.md` mentions the quiz or references.

## Alternatives and rollout
See [ADR-004](../../decisions/ADR-004-gui-runs-cli-in-background.md). Clickable links come from `content.json` instead of rewriting the Markdown files.
