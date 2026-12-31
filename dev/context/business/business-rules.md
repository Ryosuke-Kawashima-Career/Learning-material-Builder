# Business rules

These rules hold across features. The code that enforces each one is in parentheses.

## Facts and sources

- Prefer primary sources (`RESEARCH_PROMPT`).
- A claim whose source is missing or whose URL is `broken` is `unverified`. So is any claim with an unrecognized status (`build_deck.research`).
- A `blocked` URL does not make a claim unverified.
- `unverified` claims are left out of the brief (`studio.usable_claims`).

## Quiz

- Up to 5 questions, normally 3 multiple choice and 2 short answer. Fewer when there are fewer than 5 verified claims (`studio.make_quiz`).
- One question per claim, and only from `verified` claims (`studio.check_quiz`).
- Multiple choice has exactly 4 different options, and the answer is one of them.
- Questions and options appear on slides word for word. Answers appear only in the speaker notes (`studio.review`).

## Deck

- 8 to 12 content slides, not counting quiz slides.
- Content slides that state facts carry `[S#]` markers.
- Quiz slides come after the content, then a last slide titled "References".
- At most 2 font families.

## Rounds

- A round passes when it has no `high` issue.
- The final deck is the round with the fewest `high` issues; the later round wins a tie.
- After teacher feedback, the newest round with a deck becomes final, whatever its issue count, because the teacher asked for that change (`studio.finalize`).
- `app` issues are reported to the instructor but never sent to the generator.
