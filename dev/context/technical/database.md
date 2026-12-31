# Data storage

There is no database. Each lecture is a folder, `outputs/<topic-slug>/`, ignored by git.

```text
outputs/<topic>/
├── content.json      content pack (see below)
├── brief.md          instructions for the generator
├── quiz.md           quiz before review flags
├── run.log           output of the last GUI-started run
├── chat.json         GUI chat history: [{role, text}]
├── round-N/          brief.md, template.pptx, deck.pptx, review.json
│                     external tools add make_deck.py and generator.log
│                     later rounds add previous.pptx and feedback.md
└── final/            deck.pptx, quiz.md, sources.md, report.md, state.json
```

`preview/` folders beside a deck hold cached slide images and `stamp.txt` (deck modification time and size).

## `content.json`

| Field | Content |
| :--- | :--- |
| `topic`, `title`, `subtitle`, `presenter`, `organization`, `date` | Cover data |
| `intro`, `key_points`, `details`, `why_it_matters`, `comparison`, `summary`, `closing` | Sections. Sections with facts keep their claims in `citations`. |
| `sources` | `{id, title, url, primary, url_status}` |
| `claims` | Flat copy of all citations with ids: `{id, section, claim, source_id, status, note}`. Rebuilt on each build. |
| `quiz` | `{id, type, question, options, answer, explanation, claim_id, source_id}` |
| `research_notes`, `search_results` | Live runs only |
| `live_topic` | Set only by live `studio.py` runs. Research is reused when it equals the requested topic and `--fresh` is not set. |

`note` and `url_status` can be missing in sample data. `review.json` is a list of `{slide, kind, severity, message}`, where slide 0 means the whole deck. `state.json` holds the final round number and the generator.

## Lifecycle

- A full build deletes the old `round-*` folders. Teacher feedback adds a round and keeps the earlier ones.
- `build_deck.py` and `studio.py` use the same default folder. `studio.py` only reuses a `content.json` that has a matching `live_topic`, and otherwise overwrites it. Use `--out` to keep both.
- `sample_content.json` is also the shape Gemini must return, so don't add keys such as `quiz` to it. Sample questions live in `sample_quiz.json`.
