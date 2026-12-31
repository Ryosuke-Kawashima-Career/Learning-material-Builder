# ADR-004 · The GUI runs the CLI as a background process and reads its files

**Status:** Implemented. Recorded from the earlier plans.

**Context.** The GUI first ran `studio.py` and read its output inside the Streamlit script. The page was blocked for minutes, clicking a widget lost the log, and partial results stayed hidden.

**Decision.** The GUI starts `studio.py` as a background process that logs to `run.log`. A Streamlit fragment polls every 2 seconds. All results are read from `outputs/<topic>/`.

**Alternatives.** A Python thread inside Streamlit, or a separate job server. The process approach needed no new dependency, survives page reruns, and keeps a CLI crash away from the GUI.

**Consequences.**
- The CLI stays the single source of truth, and both ways of working give the same files.
- The file layout in `outputs/` is a contract between the two.
- The job list is in memory, so restarting Streamlit loses track of running jobs.
