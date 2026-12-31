---
name: evaluate
description: Evaluate changes to the deck review, prompts or generators.
---
Evaluate changes to the deck review, prompts or generators. Run uv run python -m evals.run, which compares the review's issue kinds with the expected ones for decks with known defects. When a review rule changes, add a case for it and report misses and false alarms. The evals are offline: for changes to prompts, the Gemini content check or a generator, also report a live run with its topic, tool, rounds and issue counts, and ask before spending API quota. State any missing evidence.
