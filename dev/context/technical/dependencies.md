# Dependencies

Python 3.12 or newer, managed with `uv`. Versions are in `pyproject.toml` and `uv.lock`.

| Purpose | In use |
| :--- | :--- |
| Research, fact-check, quiz, content check | `google-genai`, with Google Search grounding for research and fact-check |
| Reading and writing slides | `python-pptx` |
| URL checks and redirect resolution | `httpx` |
| Configuration | `python-dotenv`, `argparse` |
| GUI | `streamlit` |
| Slide images | `pywin32` and Microsoft PowerPoint (Windows only) |

`GEMINI_API_KEY` is required for live runs. The default model is `gemini-3.5-flash`; change it with `GEMINI_MODEL` or `--model`. The model must support Search grounding. `gemini-2.5-flash` rejected grounding on this project's key.

The slide template, `templates/lecture_slides_template.pptx`, is not in git and must be supplied separately.

## External slide generators

At least one is needed for real decks. Results below were recorded on 2026-11-28; sign-in and model access can change.

| Tool | Notes | Time for one test topic |
| :--- | :--- | ---: |
| `claude` | On Windows it runs commands through PowerShell, so `--allowedTools` needs `PowerShell(uv:*)` as well as `Bash(uv:*)`. | about 4.2 min, including 1.5 min research |
| `codex` | The sandbox has no network, so `python-pptx` must already be in the `uv` cache. Its configured model must be available to the account. | about 4.1 min |
| `gemini` | Needs its sign-in set to the Gemini API key; the personal Google sign-in is no longer supported. | about 21.6 min, 2 rounds |

## Considered but not used

The original stack list also named MarkItDown, PyMuPDF, Pydantic, Mermaid, Matplotlib and Typer. None is installed. MarkItDown and the diagram tools relate to [backlog](../../strategy/milestones.md) items. Pydantic is proposed in [004](../../specs/004-service-apis/design.md).

## Platform notes

- LibreOffice was not installed on the original development machine, so PowerPoint is the only slide renderer.
- PowerPoint automation needs `CoInitialize` in every thread, and Streamlit runs scripts in threads.
- The Windows console uses cp932 on that machine. Printing slide text with characters such as an en dash crashes unless `PYTHONIOENCODING=utf-8` is set. `studio.py` prints fixed messages in ASCII, and the GUI sets the variable.
