# acceptance

Nothing here has been verified yet, except M-10 by checking file names in the history on 2026-12-31.

| ID | Given / When / Then |
| :--- | :--- |
| M-1 | Given a topic file and a reference file, when one command runs, then a deck, source list and fact-check results are created. |
| M-2 | Given the two topic files, when the same command runs for each, then both finish with no code change and cover every required keyword. |
| M-3 | Given a finished deck, then every factual statement leads to a source with URL, title and retrieval time. |
| M-4 | Given a deck with an invented fact and a reversed fact, then neither is "supported", and both are in the lecturer's list with a reason. |
| M-5 | Given each final deck, then it has about 30 slides, uses only official layouts, and its text, tables and shapes can be edited in PowerPoint. |
| M-6 | Given a fresh clone, supplied files and a key, when the README is followed, then a comparable deck is made, with and without a new search. |
| M-7 | Given the tracked files and the full history, then no supplied file or `.pptx` is found. |
| M-8 | Given a page refused by `robots.txt`, then it is not fetched and its claims are "cannot confirm". |
| M-9 | Given the frozen final run, then every row in the table below has a target, a basis and a result. |
| M-10 | Given the tracked files and the full history, then the secret check finds nothing. |
| M-11 | Given the README, then the required section has all five parts. |
| R-1 | Given slides with added overflow and overlap, then both are detected and the next version fixes them. |
| R-2 | Given a finished deck, then one file shows sources, results and reasons for each slide. |

## Quality targets

**Targets are starting proposals, not measured or justified yet.** Set the final values and their basis before P5 begins.

| Aspect | Measure | Starting target |
| :--- | :--- | :--- |
| Accuracy | Agreement with at least 50 hand-labelled claims | 90% or more |
| Error detection | Share of deliberately added errors found | 90% or more |
| False alarms | Share of correct claims flagged | 15% or less |
| Sources | Claims with a source; share from primary sources | 100%; 70% or more |
| Finish | Overflow and overlap found by eye in the final decks | 0 |
| Usefulness | Preference between two versions, judged by a few people | Final version preferred by most |
| Repeatability | Spread in slide count, accuracy and layout issues over 3 runs | Slide count within 10% |
| Time and cost | Per topic, measured | 30 min or less; cost to be set after D3 |

## Test path and release threshold
Put tests in `tests/` and measured evaluations in `evals/`. Submit only when M-1 to M-11 pass, CI is green, and both deliverables have been checked against [requirements](requirements.md).
