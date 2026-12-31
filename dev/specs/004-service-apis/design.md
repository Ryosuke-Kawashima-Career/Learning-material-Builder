# design

**Draft.** Endpoints, schemas and examples are in the [microservices plan](context/microservices-plan.md), sections 3 to 6.

## Interfaces and data flow

| Proposed process | Contains | Replaces |
| :--- | :--- | :--- |
| `content-api` | Research, fact-check, content, quiz | `build_deck.research()`, `make_quiz()` |
| `deck-api` | Templates, brief, generators | `write_brief()`, `run_cli()`, `build_pptx()` |
| `review-api` | Review, rendering | `review()`, `content_check()`, `preview.py` |
| `studio-api` | Projects, rounds, chat, final pick. The only one with a database. | Workflow in `studio.py`, jobs in `gui.py` |

A shared package, `lmb-core`, holds the schemas and the Gemini helper. Proposed stack: FastAPI and Pydantic v2, with files passed by reference.

## Failure modes

| Risk | Proposed handling |
| :--- | :--- |
| Slide tools run AI-written code | One isolated work folder and container or VM per job, no other secrets, limited network. Callers never supply a raw prompt. |
| Tool sign-ins belong to one machine and user | Workers run where the tools are signed in. Check each tool's terms before offering it to others. |
| Jobs lost on restart | Persistent job queue |
| Repeated paid calls | Idempotency keys and cached research |

## Alternatives and rollout
Stop after the shared library if every caller uses Python. Otherwise roll out in the order in [tasks.md](tasks.md); each step leaves a working app.
