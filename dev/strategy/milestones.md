# Milestones

GitHub owns live status. Link the parent issues here when they exist.

## M1 · Verified deck from one command (done)
Exit: two topics produce an editable deck and a source list with the same command. See [001](../specs/001-verified-content-deck/requirements.md).

## M2 · Quiz, external generators and review loop (done)
Depends on M1. Exit: `claude`, `codex` and `gemini` each produce a deck from the same content pack that ends with no `high` issues. See [002](../specs/002-slide-studio/requirements.md).

## M3 · Teacher GUI (implemented, verification not recorded)
Depends on M2. Exit: a teacher can build, view, and revise a lecture from the browser while the page stays usable. See [003](../specs/003-studio-gui/requirements.md). The old plans list verification steps but no results.

## M5 · PJT05 submission (top priority, planned)
Due **2027-03-01 12:00**. Builds on M1 and M2, and comes before M4. Exit: all mandatory requirements pass for both assigned topics, and the repository URL and PDF are submitted. See the [requirements](../specs/005-pjt05-submission/requirements.md) and [gap plan](../specs/005-pjt05-submission/tasks.md).

## M4 · Reusable service APIs (draft, not accepted)
Depends on M2, and on M3 for the GUI client step. Exit: another project can make a fact-checked quiz with one API call. See [004](../specs/004-service-apis/requirements.md). Open questions must be answered first.

## Backlog

Collected from the earlier plans. **Not prioritized.**

**Content**
- Accept reference files as sources (`--refs`, possibly with MarkItDown). This was in the original request.
- Compare claims with the text of the cited page, not only check that the page loads.
- Draw diagrams (Mermaid or Matplotlib).

**Quiz**
- Difficulty level per question; some current questions nearly restate the slide.
- More types, such as true/false and ordering.
- Export to Google Forms, Moodle (GIFT) and Kahoot.

**Slides and review**
- Review rendered slide images with a vision model. This would catch small text spills, overlaps with decoration and half-empty slides, which the current checks miss.
- Measure text width instead of counting characters.
- Variable slide count in the template builder.
- Run all generators and let the instructor pick (`--generator all`).
- Show rounds side by side in the GUI.

**Quality**
- Automated tests for the GUI and `preview.py`. The other scripts are covered by `tests/` and `evals/`.
- An evaluation of the Gemini content check on decks with known errors. It needs paid calls.
