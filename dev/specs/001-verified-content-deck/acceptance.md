# acceptance

Automated tests are in `tests/test_build_deck.py` and use a fake Gemini. Other evidence is manual, from the [MVP plan](context/mvp-plan.md).

| ID | Given / When / Then | Evidence |
| :--- | :--- | :--- |
| VC-01 | Given a key and template, when the command runs for "Intro to RAG" and "WebAssembly basics", then each gives `deck.pptx`, `sources.md` and `content.json`. | Both topics run live; topic handling: `ResearchTests` |
| VC-02 | Given a live run, then `sources.md` lists real URLs, not Google redirect links. | Live run; `ResearchTests` |
| VC-03 | Given a URL returning 404 or 410, then it is `broken`. Given another error code, such as 403, then it is `blocked`. | `UrlTests` |
| VC-04 | Given a claim citing a broken URL, then it is `unverified`, whatever Gemini said. | `ResearchTests` |
| VC-05 | Given a finished deck, when opened in PowerPoint, then it looks like the template and text can be edited. | Look: manual check. Text and `[CHECK]` tags: `TemplateDeckTests` |
| VC-06 | Given a fresh copy with the template and `.env`, when following only the README, then both decks are made. | Manual check; the README has since been rewritten |
| VC-07 | Given no API key, when run with `--mock`, then a deck is made. | `TemplateDeckTests`, `ContentShapeTests` |

## Test path and release threshold
`uv run python scripts/check.py` must pass. `TemplateDeckTests` is skipped when the template is missing, because it is not in git. Changes to prompts also need a live run.
