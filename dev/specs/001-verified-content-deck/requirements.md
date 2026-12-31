# requirements

**Status:** Implemented in `build_deck.py`. Recorded from the [original request](context/original-request.md), the [MVP plan](context/mvp-plan.md) and the code.

## User outcome
An instructor enters a topic and gets an editable, researched deck with a record of where each fact came from.

## Requirement IDs and observable behavior

- **VC-01** One command takes a topic and runs research through `.pptx` creation. Different topics need no code changes.
- **VC-02** Research uses web search, prefers primary sources, and records the pages found with their real URLs.
- **VC-03** Each cited URL is checked and marked `ok`, `blocked` or `broken`.
- **VC-04** Each claim is marked `verified`, `partially_verified` or `unverified`. A claim with a missing source or broken URL is `unverified`.
- **VC-05** The deck is built from the supplied template, and its text is editable. Claims that aren't fully verified have a `[CHECK]` tag in the speaker notes.
- **VC-06** A user can set up and regenerate a deck by following the README.
- **VC-07** `--mock` builds a deck from sample content with no API calls.

## Exclusions
Reference-file input, diagrams, a variable number of slides, and comparing claims with the text of the cited page.
