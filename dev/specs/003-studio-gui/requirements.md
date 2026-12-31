# requirements

**Status:** Implemented in `gui.py` and `preview.py`. Recorded from the [idea](context/idea.md), the [first plan](context/implementation-plan.md), the [fixes plan](context/fixes-plan.md) and the code.

## User outcome
A teacher can create, check and revise a lecture from one browser page, without using the command line.

## Requirement IDs and observable behavior

- **GUI-01** The teacher enters a topic, chooses the generator, rounds, mock content and fresh research, and starts a build.
- **GUI-02** The page stays usable during a run and shows its latest log lines. One run per lecture; other lectures can still be used.
- **GUI-03** Results appear when ready: content, quiz and sources after research, and each round's deck after its review.
- **GUI-04** The teacher can open any lecture in `outputs/`, including ones built from the command line, and browse its files.
- **GUI-05** Slides appear as images with speaker notes. If images can't be made, slide text is shown. The deck can be downloaded.
- **GUI-06** Claims, quiz answers and sources link to their web pages. Doubtful quiz questions are marked.
- **GUI-07** A chat message runs one revision round and gets a reply when it finishes. The history survives a page reload.
- **GUI-08** A failed run shows its last log lines.

## Exclusions
User accounts, hosting for several users, side-by-side rounds, and links added to the `.md` files or deck.
