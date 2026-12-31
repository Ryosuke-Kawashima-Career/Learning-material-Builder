# ADR-002 · Separate Gemini calls for research and slide JSON

**Status:** Implemented. Recorded from the earlier plans.

**Context.** When one prompt asked for both web search and JSON output, Gemini often skipped the search.

**Decision.** One grounded call writes research notes. A second call, without tools, turns the notes into JSON. The research call is retried if no search pages come back. The JSON call gets an empty skeleton of `sample_content.json`, because the model copied a filled example.

**Consequences.**
- There is one more call per topic, but sources come from real search results.
- After three attempts without search results, the run continues with a warning, and the sources come from the model's own notes.
- Gemini doesn't reliably follow length limits, so code checks every field and asks for shorter text when needed.
