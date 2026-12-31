# ADR-001 · External tools write slides, this app owns the content

**Status:** Implemented. Recorded from the earlier plans.

**Context.** The first version filled nine fixed template slides itself. The product's value is reliable, current, sourced content, while general AI tools are already good at slide design.

**Decision.** This app does the research, fact-check, quiz and review. An external command-line tool (`claude`, `codex` or `gemini`) writes and designs the deck from `brief.md`. The app reviews the result and sends feedback for a limited number of rounds.

The tool must write and run a python-pptx script, `make_deck.py`, instead of choosing its own method. This keeps the deck editable and each round reproducible.

**Consequences.**
- Tools may add facts of their own, so every round needs a content check. In testing, Gemini CLI's first deck had 20 unsupported statements, and feedback removed them in round 2.
- Rounds take minutes and depend on each tool's sign-in.
- The tools run generated code on the user's machine. Offering this to other people needs isolation; see [004](../specs/004-service-apis/design.md).

**Alternative.** Keep filling the fixed template. It remains as `build_deck.py` and the `mock` generator.
