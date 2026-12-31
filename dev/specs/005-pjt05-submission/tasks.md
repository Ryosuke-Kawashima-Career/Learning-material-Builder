# tasks

## Gap plan

Target dates are a proposal and assume steady part-time work. The order matters more than the dates. If time runs short, drop items from the bottom of [What to cut first](#what-to-cut-first).

| Phase | Target | Outcome | Covers |
| :--- | :--- | :--- | :--- |
| P0 Foundations | 4–6 Jan | Safe public repository, decisions made | License, M-7, M-10 |
| P1 Template and 30 slides | 7–17 Jan | Both topics render on the official template | M-2, M-5 |
| P2 Inputs and records | 18–24 Jan | Topic files, reference files, complete source records | M-1, M-3, M-6, M-8 |
| P3 Fact-check of slides | 25 Jan – 3 Feb | Three-way results against source text | M-4 |
| P4 Visual check and report | 4–10 Feb | Automatic fixes, one lecturer report | R-1, R-2 |
| P5 Evaluation | 11–17 Feb | Targets and measured results | M-9 |
| P6 README and PDF | 18–24 Feb | Both deliverables ready | M-11, PDF |
| Buffer and submit | 25–28 Feb | Submitted before the last day | |

Submissions open 25 January. The deadline is **1 March 2027, 12:00**.

### P0 Foundations
1. Answer D1 to D5. Send D2 and the missing reference materials to the course question form.
2. Add the Apache 2.0 `LICENSE`.
3. Read the template and reference files from a path outside the repository, set in `.env`. Add it to `.env.example`.
4. Add CI that runs `scripts/check.py`, and fails on committed `.pptx` files or secrets.
5. Keep the offline tests in `tests/` and the review cases in `evals/` passing. Extend them with each phase.

### P1 Template and 30 slides (after D1)
1. Define the slide plan: layout, title, blocks (text, table, shapes), claim ids and notes.
2. Write the renderer for the official layouts, including editable tables and simple diagrams (O-2).
3. Add the outline step, with about 30 slides split into chapters.
4. Write Japanese content. Fix character width, the citation rule and folder names.
5. Build both topics from hand-written plans first, then from the LLM.

### P2 Inputs and records
1. Topic files with audience, required content and keywords for both topics.
2. Reference-file input. Label these sources separately from web pages.
3. Save retrieval time, publication or update date when available, and key points in our own words.
4. Check `robots.txt` before fetching. Keep fetched text only in an ignored local folder.
5. Check slides for long passages copied from sources.
6. Regenerate a deck from saved records without a new search.

### P3 Fact-check of slides (after P1 and P2)
1. Extract claims from the finished `.pptx`: product names, numbers, dates, specifications, commands.
2. Compare each with the saved source text, and store the result, reason and slide number.
3. Write the list of items for the lecturer.
4. Start the labelled evaluation set here, so prompts are tuned with evidence. Keep some examples unseen for P5.
5. Test with instructions hidden in a fetched page.

### P4 Visual check and report
1. Render slides to images on Windows and Linux.
2. Detect overflow, overlap, empty space and template departures. Fix only the affected slides, with a limit on rounds.
3. Write the lecturer report by slide.
4. Add talking points to the notes (O-4).

### P5 Evaluation
1. Run the measurements in [acceptance](acceptance.md) for both topics and save the results.
2. Fix the largest problem, then measure again to show before and after.
3. Freeze the final run. Copy its source list and fact-check results to a tracked `submission/` folder.

### P6 README and PDF
1. Write the README section, including time, cost, models, sources and licenses.
2. Test the README from a fresh clone.
3. Write the PDF, with images of all slides for both topics.
4. Check for a newer order version, make the final checks and submit.

## What to cut first

1. O-1, O-3, O-5 and O-6. None is planned above. O-3 fits the Git topic best if there is time.
2. The external-tool route and GUI changes for the new flow.
3. Automatic fixing in R-1; keep detection and report the issues.

Never cut M-1 to M-11, the license or the PDF.

## Working rules
Make small commits with clear messages and push at the end of each working day. The history is part of the evaluation.

## Linked issues for live status
None yet. Suggested: one issue per phase.
