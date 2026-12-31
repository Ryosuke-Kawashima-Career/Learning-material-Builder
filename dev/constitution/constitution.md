# Engineering principles

- **Sourced content only.** Only claims with a source and a `verified` or `partially_verified` status may reach the slides. This applies on every path: first round, later rounds and teacher feedback.
- **Verified quiz only.** Each quiz question is built from exactly one `verified` claim and keeps its source. The slide generator never changes a question or an answer.
- **Show doubt, don't hide it.** Mark anything not fully verified, and report issues still open in the final deck.
- **Editable output.** Decks are real `.pptx` files with editable text.
- **Protect secrets.** API keys stay in `.env`, which is not committed. Never put keys in logs, briefs, prompts or fixtures.
- **Synthetic fixtures.** Develop and test with `--mock` and the sample files, so no paid calls are needed.
- **Preserve public contracts** unless a change is explicitly accepted. The contracts are the command-line flags in the README and the files under `outputs/<topic>/`.
- **Never weaken a check to make a deck or a test run pass.**
- **Record material trade-offs in an ADR** in `dev/decisions/`.
