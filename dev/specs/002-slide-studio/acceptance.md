# acceptance

Automated tests are in `tests/test_studio.py` and `evals/run.py`. They use a fake Gemini and scripted generators, so live results are manual evidence, recorded on 2026-11-28 in the [implementation plan](context/implementation-plan.md).

| ID | Given / When / Then | Evidence |
| :--- | :--- | :--- |
| ST-01 | Given a signed-in tool, when a live build runs, then `final/` has the deck, quiz, sources and report. | Live Claude run, about 4.2 min; `WorkflowTests` |
| ST-02 | Given at least 5 verified claims, then the quiz has 5 questions on 5 different claims. | Live run; `QuizTests` |
| ST-03 | Given one content pack, when each tool runs, then each ends with 0 issues. | Claude and Codex in 1 round, Gemini in 2. Brief contents: `BriefAndFeedbackTests` |
| ST-04 | Given a deck with a reworded question, a visible answer, an unknown `[S9]`, an incomplete References slide, and overflowing text, then each is reported. | `evals/run.py`, one case per defect |
| ST-05 | Given an invented fact and a reversed fact, then they are reported as `unsupported` and `contradicts`. | Live check caught both. Severity mapping: `ReviewTests` |
| ST-06 | Given 20 unsupported statements in round 1, when feedback is sent, then round 2 has none. | Gemini CLI run; `WorkflowTests` |
| ST-07 | Given mock rounds with 11 and then 5 `high` issues, then round 2 is final and the report shows both. | `evals/run.py`; `FinalPickTests` |
| ST-08 | Given a wrong quiz answer, then it is reported as `quiz_answer_wrong`. | Live check caught it. `[CHECK]` tag: `QuizTests` |
| ST-09 | Given an earlier live build, when the same topic runs again, then research is skipped. | `WorkflowTests` |
| ST-10 | Given a finished build, when `--feedback` runs, then a new round starts with the teacher's text and becomes final. | `WorkflowTests` |
| ST-11 | Given `--mock --generator mock`, then the loop finishes without a key or tool. | `evals/run.py` |

Command for ST-07 and ST-11:

```powershell
uv run studio.py --topic "Intro to RAG" --mock --generator mock --out outputs/demo-mock
```

The 5 remaining `no_citation` issues are expected, because the mock generator doesn't add `[S#]` markers.

## Test path and release threshold
`uv run python scripts/check.py` must pass. The mock build in `evals/run.py` is skipped when the template is missing. Changes to prompts, the content check or a generator command also need a live run.
