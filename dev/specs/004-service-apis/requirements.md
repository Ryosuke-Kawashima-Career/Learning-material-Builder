# requirements

**Draft.** Not accepted and not implemented. Summarized from the [microservices plan](context/microservices-plan.md).

## User outcome
Developers of other projects can reuse single parts of this app, such as the fact-checker, quiz maker or deck reviewer, without running the whole workflow.

## Requirement IDs and observable behavior

- **API-01** Research, fact-check, content, quiz, deck, review and rendering can each be called on their own.
- **API-02** Content, claims, quizzes and issues use shared schemas that don't depend on one slide template. Claim ids never change after creation.
- **API-03** Long work returns a job that clients can poll or stream.
- **API-04** A studio service runs the full workflow and stores projects, rounds, chat and the final result.
- **API-05** The GUI and the existing commands keep working, as clients of the libraries or services.
- **API-06** Decks can be rendered without PowerPoint, using LibreOffice on servers.
- **API-07** External slide tools run isolated from each other and from secrets.

## Exclusions
Public hosting and billing are not covered by the plan.

## Open questions
1. Does a claim have one source or several? Decide before the schemas.
2. Who are the other projects? If all use Python, a shared library may be enough and HTTP services unnecessary.
3. Is the content outline only for lectures?
4. Where do deck workers run once several people use them? This decides sign-in and isolation.
