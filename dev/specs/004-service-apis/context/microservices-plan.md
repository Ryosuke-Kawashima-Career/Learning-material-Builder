> **Historical record**, copied from `dev_old/plans/microservices_plan.md`. Paths and status are as they were when written. The files one level up are current.

# Microservices Plan: Reusable API Modules

Idea: split Learning Material Builder into small API servers that other projects can call on their own (for example, a fact-checker for a blog tool, or a deck reviewer for any `.pptx`).

Today the app is three Python scripts that share data through files in `outputs/<slug>/`. This plan says which modules to cut out, what each API looks like, and in what order to do the work.

---

## 1. What the code does today, and where to cut

| Job today | Code | Reusable outside this app? | Becomes |
| :--- | :--- | :--- | :--- |
| Web research with Gemini + Google Search | `build_deck.research()` steps 1, `ask()`, `resolve_redirect()` | Yes: any "research a topic, with sources" tool | **research** |
| URL check + claim fact-check | `url_status()`, `FACT_CHECK_PROMPT` | Yes: any text with citations | **factcheck** |
| Turn notes into slide sections + claims | `SLIDES_PROMPT`, `check_shape()`, `shorten()`, `LIMITS` | Partly: the section writing is generic, fitting text to boxes is tied to one template | **content** (generic) + **deck** (template fitting) |
| Quiz from verified claims | `make_quiz()`, `check_quiz()`, `write_quiz_md()` | Yes: any "quiz from facts" tool | **quiz** |
| Write a deck (external CLI or template) | `run_cli()`, `GENERATORS`, `mock_generate()`, `build_pptx()`, `write_brief()` | Yes: "brief in, `.pptx` out" | **deck** |
| Review a deck | `review()` (rule checks), `content_check()` (LLM) | Yes: QA for any `.pptx` | **review** |
| Slide images | `preview.export_pngs()` (PowerPoint COM, Windows only) | Yes | **render** |
| Rounds, feedback loop, final pick, reports | `run_round()`, `finalize()`, `revise()`, `write_report()`, `write_feedback()` | No: this is the app's workflow | **studio** (orchestrator) |
| Background jobs, chat history, file browser | `gui.py` | No | GUI, now a client of **studio** |

### Couplings to remove first

These make the current code hard to split. Each one has a fix in the schemas below.

1. **Content is shaped like one template.** Section keys come from `v1.DECK` (`intro`, `key_points`, ...), list lengths from `sample_content.json`, and text limits from `LIMITS`. A content pack should be a plain list of sections. Fitting text into boxes belongs to the template that draws it.
2. **Claim ids depend on slide order.** `claims_of()` numbers claims `C1, C2, ...` by walking `DECK`. Ids must be given once, when the claim is made, and never change.
3. **Claims live inside sections** (`content[key]["citations"]`). Store claims in one flat list, and let sections point to them by id.
4. **Quiz flags are found by parsing text.** `flagged_quiz()` checks whether a message starts with `"Q1:"`. Issues need a `question_id` field.
5. **The file system is the database.** `round-N/`, `final/state.json`, `chat.json` and `content.json` (with the `live_topic` cache rule) hold the workflow state. Move this into the studio service's store; keep files only as stored artifacts.
6. **One process does everything.** The GUI starts `studio.py` and reads its log. Long work becomes jobs with a status that clients can poll or stream.

---

## 2. Services

```text
                      ┌──────────────────────────── studio (orchestrator) ─────────────────────────────┐
  GUI / CLI / ──────► │ projects, rounds, feedback chat, final pick, reports                          │
  other apps          └──┬──────────┬──────────┬──────────┬──────────┬──────────┬──────────────────────┘
                         ▼          ▼          ▼          ▼          ▼          ▼
                     research   factcheck   content     quiz       deck      review ───► render
                     (Gemini +  (URLs +     (notes →   (claims →  (brief →  (deck +     (deck →
                      Search)    claims)     sections)  quiz)      .pptx)    facts →     PNGs)
                                    ▲          │                     │       issues)
                                    └──────────┘                     ▼
                                    content calls factcheck      artifact store (S3 / MinIO / disk)
```

| Service | Stateful? | Calls an LLM? | Runtime needs | Typical call time |
| :--- | :--- | :--- | :--- | :--- |
| research | no | Gemini + Search | `GEMINI_API_KEY` | 30–60 s |
| factcheck | no | Gemini + Search | `GEMINI_API_KEY`, outbound HTTP | 10–40 s |
| content | no | Gemini | `GEMINI_API_KEY` | 20–40 s |
| quiz | no | Gemini | `GEMINI_API_KEY` | 10–20 s |
| deck | jobs only | `claude` / `codex` / `gemini` CLI | signed-in CLIs, `uv`, templates, sandboxed work folder | 3–15 min |
| review | no | Gemini (content check only) | `GEMINI_API_KEY` | 1–30 s |
| render | cache only | no | Windows + PowerPoint, **or** LibreOffice | 5–20 s |
| studio | **yes** (DB) | no | DB, artifact store, URLs of the other services | — |

Recommended grouping for the first deploy, so there are not 8 servers to run: **content-api** (research + factcheck + content + quiz in one process, separate routers), **deck-api**, **review-api** (with render), **studio-api**. The routers keep their own URL prefixes, so any of them can move to its own server later without changing clients.

Shared code that is **not** a service: the Pydantic schemas and the LLM call helper (today's `ask()`, with JSON retry). Put them in one package, `lmb-core`, that every service imports.

---

## 3. Shared conventions (all services)

| Topic | Rule |
| :--- | :--- |
| Style | REST + JSON, FastAPI + Pydantic v2, OpenAPI served at `/openapi.json` |
| Versions | URL prefix `/v1`. Add fields freely; renaming or removing a field means `/v2` |
| Auth | `Authorization: Bearer <api key>` between services; one key per calling app |
| Errors | `application/problem+json` (RFC 9457): `{type, title, status, detail, errors?}` |
| Long work | Any call that can take more than ~30 s also has an async form: `POST` returns `202` + a `Job`; poll `GET /v1/jobs/{id}` or stream `GET /v1/jobs/{id}/events` (SSE) |
| Sync vs async | Short calls accept `?wait=true` (default) and answer in the response; `?wait=false` returns a `Job` |
| Files | Never inline in JSON. Upload to the artifact store, pass an `ArtifactRef`. Small text outputs (Markdown) can be inline |
| Retries | `Idempotency-Key` header on every `POST` that starts paid LLM work |
| LLM model | Each service has a default model from env (`GEMINI_MODEL`); requests may pass `options.model` |
| Language | `language` field (BCP 47, default `"en"`) on research, content and quiz requests, so non-English lectures are possible later |
| Health | `GET /healthz` (process alive), `GET /readyz` (API key set, CLI found, PowerPoint reachable, ...) |
| Tracing | Pass `X-Request-Id` through every call; log it |

---

## 4. Shared schemas (`lmb-core`)

Written as Pydantic models, because the services will be Python. Ids are strings with a prefix so mistakes are easy to see (`S1`, `C1`, `Q1` stay valid inside one pack; global ids are UUIDs).

```python
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl

# ---------- sources and claims

UrlStatus = Literal["unchecked", "ok", "blocked", "broken"]
ClaimStatus = Literal["unchecked", "verified", "partially_verified", "unverified"]

class Source(BaseModel):
    id: str                        # "S1", unique within a pack
    title: str
    url: HttpUrl                   # real target, never a Google redirect link
    primary: bool = False          # paper, official docs, standard, spec
    url_status: UrlStatus = "unchecked"

class Claim(BaseModel):
    id: str                        # "C1", given at creation, never renumbered
    text: str                      # today: "claim"
    source_id: str | None          # today one source per claim; keep a list for later?
    status: ClaimStatus = "unchecked"
    note: str = ""                 # fact-checker's reason

class SearchPage(BaseModel):
    title: str
    url: HttpUrl

# ---------- content (template-free)

class Section(BaseModel):
    key: str                       # "intro", "key_points", ... free text, not a fixed set
    role: Literal["intro", "points", "details", "why", "comparison", "summary", "other"] = "other"
    title: str
    subtitle: str | None = None
    body: str | None = None
    points: list[str] = []
    callout: dict | None = None    # {"title": str, "text": str}
    columns: list[dict] = []       # comparison: [{"title": str, "text": str}, ...]
    claim_ids: list[str] = []      # claims this section relies on

class ContentPack(BaseModel):
    id: str                        # UUID
    topic: str
    audience: str = "university students meeting the topic for the first time"
    language: str = "en"
    title: str
    subtitle: str = ""
    sections: list[Section]
    claims: list[Claim]            # flat, in a stable order
    sources: list[Source]
    research_notes: str = ""
    search_results: list[SearchPage] = []
    created_at: datetime

# ---------- quiz

class QuizQuestion(BaseModel):
    id: str                        # "Q1"
    type: Literal["multiple_choice", "short_answer"]
    question: str
    options: list[str] = []        # exactly 4 for multiple_choice
    answer: str
    explanation: str
    claim_id: str
    source_id: str

class Quiz(BaseModel):
    id: str
    pack_id: str
    questions: list[QuizQuestion]

# ---------- review

Severity = Literal["high", "medium", "low", "app"]   # app = the quiz/content is at fault, not the deck

class Issue(BaseModel):
    slide: int = 0                 # 1-based; 0 = whole deck
    kind: str                      # "overflow", "no_citation", "quiz_reworded", "unsupported", ...
    severity: Severity
    message: str                   # written as an instruction to the deck generator
    checker: Literal["rules", "content"]
    question_id: str | None = None # replaces parsing "Q1:" out of message
    claim_id: str | None = None

# ---------- files and jobs

class ArtifactRef(BaseModel):
    id: str
    media_type: str                # "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    sha256: str
    size: int
    url: HttpUrl                   # signed or internal download URL

JobStatus = Literal["queued", "running", "succeeded", "failed", "cancelled"]

class Job(BaseModel):
    id: str
    type: str                      # "research", "generation", "build", ...
    status: JobStatus
    progress: dict = {}            # {"step": "fact_check", "message": "Checking 8 claims", "percent": 60}
    result: dict | None = None     # the endpoint's normal response body when succeeded
    error: dict | None = None      # problem+json when failed
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
```

---

## 5. Service APIs

### 5.1 research

Topic in, notes with real source pages out. No slide knowledge at all.

| Method | Path | Body → Response |
| :--- | :--- | :--- |
| `POST` | `/v1/research` | `ResearchRequest` → `ResearchResult` (or `Job` with `?wait=false`) |
| `GET` | `/v1/jobs/{id}` | → `Job` |

```jsonc
// POST /v1/research
{
  "topic": "Intro to RAG",
  "language": "en",
  "words": 600,                                  // note length
  "source_policy": "prefer_primary",             // prefer_primary | any
  "focus": ["key concepts", "how it works", "why it matters", "comparison", "recent developments"],
  "options": {"model": "gemini-3.5-flash", "min_pages": 1, "max_attempts": 3}
}
// 200
{
  "topic": "Intro to RAG",
  "notes": "RAG combines ... (Lewis et al. 2020, https://arxiv.org/abs/2005.11401) ...",
  "pages": [{"title": "Retrieval-Augmented Generation for ...", "url": "https://arxiv.org/abs/2005.11401"}],
  "searched": true,                              // false = Gemini answered without searching
  "model": "gemini-3.5-flash"
}
```

Redirect links from grounding metadata are resolved inside the service, so `pages[].url` is always the real URL.

### 5.2 factcheck

Two independent tools. Useful for any text with citations.

| Method | Path | Body → Response |
| :--- | :--- | :--- |
| `POST` | `/v1/urls/check` | `{urls: [str]}` → `{results: [{url, final_url, status: ok\|blocked\|broken, http_code}]}` |
| `POST` | `/v1/claims/verify` | `VerifyRequest` → `{claims: [Claim]}` |

```jsonc
// POST /v1/claims/verify
{
  "topic": "Intro to RAG",                       // context for the checker
  "claims": [{"id": "C4", "text": "DPR outperforms BM25 by 9%-19% absolute in top-20 accuracy.", "source_id": "S2"}],
  "sources": [{"id": "S2", "title": "Dense Passage Retrieval ...", "url": "https://arxiv.org/abs/2004.04906"}],
  "check_urls": true,                            // broken URL => claim becomes "unverified"
  "options": {"model": "gemini-3.5-flash"}
}
// 200
{
  "claims": [{"id": "C4", "text": "...", "source_id": "S2", "status": "verified", "note": "Abstract states 9%-19%."}],
  "sources": [{"id": "S2", "...": "...", "url_status": "ok"}]
}
```

Rules kept from today: any status other than `verified` / `partially_verified` becomes `unverified`; a claim whose source is missing or `broken` is `unverified`, with a note.

### 5.3 content

Research notes (or just a topic) in, a template-free `ContentPack` out.

| Method | Path | Body → Response |
| :--- | :--- | :--- |
| `POST` | `/v1/content-packs` | `PackRequest` → `ContentPack` (usually `?wait=false` → `Job`) |
| `POST` | `/v1/content-packs/validate` | `ContentPack` → `{problems: [str]}` |
| `POST` | `/v1/content-packs/export` | `{pack, format: "sources_md"}` → `text/markdown` |

```jsonc
// POST /v1/content-packs?wait=false
{
  "topic": "Intro to RAG",
  "research": null,                              // a ResearchResult; null = call research for me
  "outline": [                                   // which sections to write; default = the current lecture outline
    {"key": "intro", "role": "intro", "points": 0},
    {"key": "key_points", "role": "points", "points": 4},
    {"key": "details", "role": "details", "points": 5, "callout": true},
    {"key": "why_it_matters", "role": "why"},
    {"key": "comparison", "role": "comparison", "columns": 2},
    {"key": "summary", "role": "summary", "points": 3}
  ],
  "fact_check": true,                            // call factcheck on every claim
  "options": {"model": "gemini-3.5-flash"}
}
// 202 -> Job; Job.result is a ContentPack when it succeeds
```

The outline replaces the fixed `DECK` / `sample_content.json` shape. There are **no character limits** here; they belong to a template (see 5.5 `fit`).

### 5.4 quiz

| Method | Path | Body → Response |
| :--- | :--- | :--- |
| `POST` | `/v1/quizzes` | `QuizRequest` → `Quiz` |
| `POST` | `/v1/quizzes/validate` | `{quiz, claims, sources}` → `{problems: [{question_id, message}]}` |
| `POST` | `/v1/quizzes/export` | `{quiz, sources, format: "student_md" \| "answer_key_md" \| "full_md", flagged: [qid]}` → `text/markdown` |

```jsonc
// POST /v1/quizzes
{
  "topic": "Intro to RAG",
  "claims": [ /* Claim[]; only status == "verified" with a source_id are used */ ],
  "sources": [ /* Source[] */ ],
  "count": 5,
  "mix": {"multiple_choice": 3, "short_answer": 2},
  "rules": {"one_claim_per_question": true, "no_trivia": true},
  "options": {"model": "gemini-3.5-flash", "max_attempts": 2}
}
// 200
{"id": "…", "pack_id": null, "questions": [ /* QuizQuestion[] */ ], "dropped": [{"message": "Q3: needs exactly 4 different options"}]}
```

`validate` is today's `check_quiz()`, and needs no LLM, so other projects can use it on hand-written quizzes.

### 5.5 deck

Brief in, `.pptx` out. Owns the slide templates and the generator adapters (`claude`, `codex`, `gemini`, `template`). `template` is today's `mock` / `build_pptx()`: fills a template with no AI tool.

| Method | Path | Body → Response |
| :--- | :--- | :--- |
| `GET` | `/v1/templates` | → `[{id, name, slots, limits, artifact}]` |
| `POST` | `/v1/templates` | upload `.pptx` + slot map → template |
| `POST` | `/v1/templates/{id}/fit` | `{pack}` → `{pack, still_too_long: [{field, text, limit}]}` (today's `shorten()` against `LIMITS`) |
| `GET` | `/v1/generators` | → `[{name, available, reason?}]` (CLI on PATH and signed in?) |
| `POST` | `/v1/briefs` | `{pack, quiz, rules}` → `{markdown}` (today's `write_brief()`) |
| `POST` | `/v1/generations` | `GenerationRequest` → `202 Job` |
| `GET` | `/v1/generations/{id}` | → `Generation` |
| `POST` | `/v1/generations/{id}/cancel` | → `Job` |

```jsonc
// POST /v1/generations
{
  "generator": "claude",                         // claude | codex | gemini | template
  "brief": {"markdown": "# Lecture brief: Intro to RAG ..."},   // or {"pack": ..., "quiz": ..., "rules": ...}
  "template_id": "lecture-default",
  "previous_deck": null,                         // ArtifactRef, for a revision round
  "feedback": null,                              // {"teacher": "Make slide 4 shorter", "issues": [Issue]}
  "timeout_s": 900
}
// GET /v1/generations/{id} when done
{
  "id": "…", "status": "succeeded", "generator": "claude",
  "deck": {"id": "…", "media_type": "application/vnd…presentationml.presentation", "sha256": "…", "size": 412331, "url": "…"},
  "script": {"id": "…", "media_type": "text/x-python"},   // make_deck.py the CLI wrote
  "log": {"id": "…", "media_type": "text/plain"},         // generator.log
  "error": null,                                           // "claude timed out after 900 s"
  "duration_s": 184
}
```

The service writes `feedback.md` from `feedback` itself (teacher text first, then issues by slide, skipping `severity: app`), so callers send data, not files. Each generation runs in its own empty work folder; see §7 for sandboxing.

### 5.6 review

Any deck, plus the facts and quiz it must follow, in; a list of `Issue` out. The two checkers can be called alone.

| Method | Path | Body → Response |
| :--- | :--- | :--- |
| `POST` | `/v1/reviews` | `ReviewRequest` → `ReviewResult` |
| `POST` | `/v1/decks/inspect` | `{deck}` → `{slides: [{n, text, notes, fonts, boxes}]}` (today's `slide_info()`) |
| `POST` | `/v1/reviews/feedback` | `{issues, teacher?}` → `text/markdown` (today's `write_feedback()`) |

```jsonc
// POST /v1/reviews
{
  "deck": {"id": "…", "url": "…"},
  "checks": ["rules", "content"],                // content = Gemini, needs facts
  "facts": [ /* Claim[]; usable ones */ ],
  "sources": [ /* Source[] */ ],
  "quiz": [ /* QuizQuestion[] */ ],
  "rules": {                                     // today's constants, now per request
    "content_slides": {"min": 8, "max": 12},
    "max_fonts": 2,
    "citation_pattern": "\\[(S\\d+)\\]",
    "references_slide": "last",
    "quiz_answers_in_notes_only": true
  },
  "options": {"model": "gemini-3.5-flash"}
}
// 200
{
  "issues": [
    {"slide": 4, "kind": "overflow", "severity": "medium", "checker": "rules",
     "message": "Text \"Chunking: chunk size...\" is too long for its box: shorten it or make the box bigger."},
    {"slide": 0, "kind": "quiz_ambiguous", "severity": "app", "checker": "content", "question_id": "Q2",
     "message": "Both B and C could be read as correct."}
  ],
  "counts": {"high": 0, "medium": 1, "low": 0, "app": 1},
  "passed": true,                                // no high issues
  "slides": 14,
  "quiz_slides": {"Q1": 10, "Q2": 11}
}
```

### 5.7 render

| Method | Path | Body → Response |
| :--- | :--- | :--- |
| `POST` | `/v1/renders` | `{deck, width: 1280, format: "png"}` → `{images: [ArtifactRef], backend}` |

Cached by the deck's `sha256` (today: the `stamp.txt` with mtime + size). Two backends behind one API: `powerpoint` (Windows host, today's COM code; one render at a time, since COM is single-threaded) and `libreoffice` (Linux container). `GET /readyz` says which one is present.

### 5.8 studio (orchestrator)

The only service with a database. It runs today's loop by calling the others, and is the API the GUI uses.

| Method | Path | Body → Response |
| :--- | :--- | :--- |
| `POST` | `/v1/projects` | `{topic, settings}` → `Project` |
| `GET` | `/v1/projects` | → `[Project]` newest first (today's lecture picker) |
| `GET` | `/v1/projects/{id}` | → `Project` with pack, quiz, rounds, final |
| `POST` | `/v1/projects/{id}/builds` | `{fresh?: bool}` → `202 Job` (today's `studio.py` run) |
| `GET` | `/v1/projects/{id}/rounds` | → `[Round]` |
| `GET` | `/v1/projects/{id}/rounds/{n}` | → `Round` |
| `POST` | `/v1/projects/{id}/feedback` | `{text}` → `202 Job` (today's `--feedback`; also appends to chat) |
| `GET` | `/v1/projects/{id}/chat` | → `[{role, text, at, round?}]` |
| `GET` | `/v1/projects/{id}/final` | → `{round, deck, quiz_md, sources_md, report_md}` |
| `GET` | `/v1/projects/{id}/events` | SSE: `pack_ready`, `quiz_ready`, `round_started`, `round_reviewed`, `final_ready`, `failed` |
| `DELETE` | `/v1/projects/{id}` | → `204` |

```jsonc
// Project
{
  "id": "…", "topic": "Intro to RAG", "slug": "intro-to-rag",
  "settings": {"generator": "claude", "max_rounds": 2, "template_id": "lecture-default",
               "mock_content": false, "model": "gemini-3.5-flash", "timeout_s": 900},
  "status": "building",                          // new | building | ready | failed
  "pack_id": "…", "quiz_id": "…",
  "final": {"round": 2, "reason": "fewest_high"},  // or "teacher_feedback"
  "created_at": "2026-11-29T10:00:00Z", "updated_at": "…"
}
// Round
{
  "n": 2, "kind": "auto",                        // auto | teacher
  "generation_id": "…", "review": { /* ReviewResult */ },
  "deck": { /* ArtifactRef */ }, "feedback_md": "…", "error": null,
  "started_at": "…", "finished_at": "…"
}
```

The rules for picking the final deck (fewest high issues, later round on a tie; the newest round after teacher feedback) and the reuse rule for research (same topic and not `fresh`) stay here. `mock_content` loads the sample pack and quiz as fixtures instead of calling content and quiz.

---

## 6. One build, as calls

```text
studio                        content-api                   deck-api              review-api
  │ POST /content-packs ───────►│ research → content → factcheck
  │◄──────── Job → ContentPack ─│
  │ POST /quizzes ─────────────►│
  │◄──────────────── Quiz ──────│
  │ POST /briefs ─────────────────────────────────────────────►│
  │ POST /generations (round 1) ──────────────────────────────►│  3–15 min
  │◄──────────────────────────────────── Job → deck ArtifactRef │
  │ POST /reviews ──────────────────────────────────────────────────────────────►│
  │◄──────────────────────────────────────────────────────────────── issues ─────│
  │ high > 0 and rounds left?  POST /generations {previous_deck, feedback} ... repeat
  │ pick final; POST /quizzes/export, /content-packs/export; write report.md
```

---

## 7. Hard parts

| Problem | Plan |
| :--- | :--- |
| **External CLIs run code.** `claude` / `codex` / `gemini` write and run `make_deck.py`. As a network service this is remote code execution by an LLM. | Run deck workers in a container or VM per job: empty work folder, no secrets except the CLI's own sign-in, only PyPI reachable, CPU/time limits. Never take a raw prompt from the caller; the service builds the prompt from the brief. |
| **CLI sign-in is per machine.** The CLIs use the user's own accounts. | The deck worker runs where the CLIs are signed in (first: this PC). `GET /v1/generators` reports which ones work. Offering this to other people needs API-key based auth for each CLI and a check of each tool's terms. |
| **Render needs PowerPoint.** | Keep the PowerPoint backend for this PC; add LibreOffice for servers. Same API. |
| **Jobs survive restarts.** Today a job is a Popen in the Streamlit process. | A queue (start with a SQLite-backed table, move to Redis + RQ/Arq if needed) and workers. Studio stores job ids per round. |
| **Cost.** Every call spends Gemini quota. | `Idempotency-Key`, cache research by `(topic, language, model)`, and log tokens per request. |
| **Breaking the CLI.** `studio.py` and `build_deck.py` are documented in the README. | Keep both as thin clients: the same flags, but they call the libraries (phase 1) or the APIs (phase 3). |

---

## 8. Steps

Do it in this order. Each step leaves a working app.

| # | Step | Done when |
| :--- | :--- | :--- |
| 0 | **Schemas.** Create `lmb_core/schemas.py` with the models in §4. Write converters `legacy_to_pack()` / `pack_to_legacy()` for today's `content.json`. | Round trip of `sample_content.json` gives the same deck. |
| 1 | **Libraries, no network.** Move code into packages with pure functions on the new schemas: `research`, `factcheck`, `content`, `quiz`, `deck`, `review`, `render`. Fix couplings 1–4 from §1. `studio.py` calls these functions. | `uv run studio.py --mock --generator mock` output is unchanged; unit tests for `check_quiz`, `review`, `fit`. |
| 2 | **APIs.** Wrap each package in FastAPI routers. Deploy as the 4 grouped processes from §2. Add the job table. | Each router's OpenAPI page works; one `curl` per endpoint in `dev/api_examples.md`. |
| 3 | **Studio service.** Move rounds, final pick and chat into studio with SQLite + artifact folder. `studio.py` becomes a client. | A build through the API gives the same `final/` files as today. |
| 4 | **GUI on the API.** `gui.py` uses studio's REST + SSE instead of Popen and the file system. | GUI works with studio on another machine. |
| 5 | **Packaging for reuse.** A Python client (`lmb-client`) made from OpenAPI, Dockerfiles for content-api, review-api (LibreOffice) and studio, and a README per service. | Another project can run `docker compose up content-api` and make a fact-checked quiz with one call. |

Suggested repo layout after step 2:

```text
packages/
  lmb_core/        schemas, LLM helper, artifact store client
  lmb_research/    lmb_factcheck/  lmb_content/  lmb_quiz/
  lmb_deck/        templates, generator adapters, brief writer
  lmb_review/      rules checker, content checker, render backends
services/
  content_api/     research + factcheck + content + quiz routers
  deck_api/
  review_api/
  studio_api/
gui.py, studio.py, build_deck.py   thin clients, same flags as today
```

---

## 9. Open questions

1. **One source per claim, or several?** Today `source_id` is one string. A list (`source_ids`) is better for reuse but changes the brief, review and quiz. Decide in step 0.
2. **Who are the other projects?** If they are all Python, a shared library (step 1) may be enough, and the HTTP services (steps 2+) only matter for non-Python callers or for running on several machines.
3. **Is the content outline only for lectures?** If other projects need other shapes (blog post, handout), the `outline` in 5.3 should allow any section roles, and the brief writer should move from deck into content.
4. **Where do the deck workers run** once more than one person uses them? This decides the sign-in and sandboxing work in §7.
