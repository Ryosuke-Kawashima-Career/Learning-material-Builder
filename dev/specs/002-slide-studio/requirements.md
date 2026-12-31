# requirements

**Status:** Implemented in `studio.py`. Recorded from the [idea](context/idea.md), the [implementation plan](context/implementation-plan.md) and the code.

## User outcome
An instructor gets a well-designed deck and a quiz in which every fact and answer traces to a checked source. Students can check their understanding with the quiz.

## Requirement IDs and observable behavior

- **ST-01** One command runs the content pack, quiz, slide generation, review and final output.
- **ST-02** The quiz has up to 5 questions, each from a different `verified` claim and with its source. `quiz.md` has the questions followed by an answer key.
- **ST-03** The user can choose `claude`, `codex`, `gemini` or `mock` as the generator. It receives only usable claims, and must make an editable deck based on the template.
- **ST-04** Code rules check slide count, layout, fonts, citations, references and quiz text. A reworded question or an answer shown on a slide is a `high` issue.
- **ST-05** In live runs, statements that are unsupported by the facts or contradict them are `high` issues.
- **ST-06** While `high` issues and rounds remain, the issues go back to the generator as feedback. The default maximum is 2 rounds.
- **ST-07** The final deck is the round with the fewest `high` issues. `report.md` lists each round's results and the issues still open.
- **ST-08** A doubtful quiz answer is tagged `[CHECK]` in `quiz.md`. It is not sent to the generator and does not block a round.
- **ST-09** Research and quiz are reused for the same topic unless `--fresh` is set.
- **ST-10** `--feedback TEXT` runs one more round on the final deck, with the teacher's text first. The new deck becomes final.
- **ST-11** `--mock --generator mock` runs the whole loop with no API calls and no external tool.

## Exclusions
Quiz export, difficulty levels, reviewing rendered images, and running several generators at once.
