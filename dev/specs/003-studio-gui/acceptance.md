# acceptance

**No automated tests and no recorded results.** The earlier plans list these checks but don't say whether they passed. The GUI was not run during the migration.

| ID | Given / When / Then |
| :--- | :--- |
| GUI-01 | Given a new topic, mock content and the mock generator, when Build is pressed, then the lecture is created and selected. |
| GUI-02 | Given a running build, when another lecture is selected, then its tabs work and the build continues. Build and chat are disabled only for the running lecture. |
| GUI-03 | Given `--generator claude` with mock content, then content, quiz and sources appear before the first deck, and round 1 appears after its review. |
| GUI-04 | Given a lecture built from the command line, then it appears in the picker, and its report, brief, log and round decks open in Files. |
| GUI-05 | Given PowerPoint, then slides show as images. Given no PowerPoint, then slide text shows. |
| GUI-06 | Given a finished lecture, then links in Sources, claims and quiz answers open the source page. |
| GUI-07 | Given a finished lecture, when feedback is sent, then a new round and a chat reply appear, and both remain after a reload. |
| GUI-08 | Given a run that exits with an error, then the page shows its last log lines. |

## Test path and release threshold
Do the checks by hand in a browser. Streamlit's `AppTest` can cover a new lecture and an existing lecture loading without exceptions.
