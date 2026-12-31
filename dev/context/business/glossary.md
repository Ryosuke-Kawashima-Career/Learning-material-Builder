# Glossary

| Term | Meaning |
| :--- | :--- |
| Claim | One factual statement with an id (`C1`), a `source_id` and a fact-check status. |
| Claim status | `verified`, `partially_verified` or `unverified`. |
| Usable claim | A claim that is `verified` or `partially_verified` and has a source. |
| Source | A cited page with an id (`S1`), title, URL, primary flag and URL status. |
| Primary source | A paper, official documentation, standard or specification. |
| URL status | `ok` (loads), `blocked` (exists but refuses bots) or `broken`. |
| Content pack | `content.json`: sections, claims, sources and quiz for one topic. |
| Brief | `brief.md`: the facts, sources, quiz and rules given to the generator. |
| Generator | Whatever writes `deck.pptx`: `claude`, `codex`, `gemini` or `mock`. |
| Round | One generate-then-review pass, stored in `round-N/`. |
| Issue | One review finding with a slide number, kind, severity and message. |
| Severity | `high` blocks a round. `medium` and `low` do not. `app` means this app's own quiz is at fault, not the deck. |
| `[S#]` marker | Source reference placed after a fact on a slide. |
| `[CHECK]` tag | Marks a claim or quiz answer the instructor should check. |
| Mock content | Hand-written sample content and quiz, used without Gemini calls. |
| Mock generator | The built-in template deck builder, used without an external tool. |
