# requirements

**Status:** Draft. The course requirements are fixed; the decisions in [design](design.md) are still open.

Paraphrased from the PJT05 order (v1.0, 2026-11-23) and the course overview. IDs match the order. The originals have sharing limits, so don't copy them into this public repository. Check for a newer version before submitting, because topics and details may change.

## User outcome
The author submits two items through Omnicampus by **2027-03-01 12:00**: this repository's URL and one explanatory PDF. A lecturer gets a draft deck that needs checking and correcting, not writing from zero.

## Mandatory

- **M-1** One process takes a topic specification and reference materials, then runs research, outline, writing, fact-check and `.pptx` creation.
- **M-2** The same process handles both assigned topics; differences are input or settings only.
  - *Git と GitHub の使い方*, for students before the course: repository, commit, branch, pull request, fork, submitting work on GitHub.
  - *AI エージェント*, for students who finished lectures 1 and 2: loop, tools, memory, structured output, stop conditions.
- **M-3** Primary sources are preferred. Each fact on a slide has a recorded source with URL, title and retrieval time, and a source list is output.
- **M-4** Factual claims are extracted from the generated slides and compared with sources. Each is judged supported, not supported or cannot confirm, with evidence. The last two form a list for the lecturer.
- **M-5** Decks use the layouts of the supplied template, have editable text, tables and shapes, and about 30 slides per topic. Full-slide images are not accepted.
- **M-6** The README lets the client regenerate a comparable deck, also from saved research records (URL, title, retrieval time, key points used).
- **M-7** Supplied files are read from a fixed place outside the repository. They and any deck made from the template are never committed or submitted.
- **M-8** No text or figures are copied from sources. Site terms and `robots.txt` are respected.
- **M-9** The author sets quality targets, justifies them, measures and reports the results.
- **M-10** No secrets in the repository.
- **M-11** The README has a section named 「最終課題での取り組み」 with the work done, features, regeneration steps (environment, file locations, commands, time, cost), sources and services with their terms, and points to evaluate.

Also mandatory: a public repository under Apache License 2.0; an LLM service anyone can sign up for, named with its model in the README; no Amazon Bedrock; and research, fact-check and generation controlled by this project's own code.

## Recommended

- **R-1** Render slides to images, then detect and fix overflow, overlap, odd empty space and departures from the template.
- **R-2** One lecturer report with sources, fact-check results, and what to check and why, per slide.

## Optional, for extra credit

- **O-1** Find and replace only outdated or wrong parts of an existing deck.
- **O-2** Editable diagrams, tables and charts.
- **O-3** Run the commands and code shown on slides in isolation.
- **O-4** Speaker notes with talking points and sources.
- **O-5** English version.
- **O-6** Demo video, stored in the repository and linked from the README.

## Deliverables

**Repository:** source code, `LICENSE`, the README section, and the source list and fact-check results (with the items to check) for both topics.

**Explanatory PDF, one file:**
1. Problems, priorities and reasons.
2. Design: system diagram, process flow, source selection, technology choices.
3. What was built, with images of every generated slide for both topics. Manual edits need the original image and a list of changes.
4. Targets, their basis, method and results.
5. How the risk of remaining errors is handled, and what the lecturer checks.
6. Strengths, remaining issues and improvements for real use.

The PDF must show on its own that the tool works. The commit history and use of CI are also considered in the evaluation.

## Exclusions
The service APIs in [004](../004-service-apis/requirements.md). The quiz from [002](../002-slide-studio/requirements.md) is kept but is not part of this order.
