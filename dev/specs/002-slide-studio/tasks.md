# tasks

## Technical sequence and dependencies

All complete, except where noted.

1. Check that each external tool runs without prompts.
2. Build the loop with mock content and the mock generator.
3. Add the Claude generator. Depends on tasks 1 and 2.
4. Add live research, quiz generation and the Gemini content check.
5. Add Codex and Gemini CLI, `--timeout` and README instructions.
6. Add `--feedback`, splitting the loop into `run_round()` and `finalize()`.

Not done: following the rewritten README from a fresh clone, and the optional `--generator all`.

## Linked issues for live status
None yet.
