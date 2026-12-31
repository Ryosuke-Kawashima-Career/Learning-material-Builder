# design

**Status:** Proposal. Decisions D1 to D5 need the owner's answer before the affected work starts.

## Gap analysis (code as of 2026-12-31)

| ID | Today | Gap | Size |
| :--- | :--- | :--- | :--- |
| M-1 | `--topic` only; no separate outline step | Topic settings, reference files, reviewed outline | M |
| M-2 | Neither assigned topic has been built. Prompts are in English | Two topic files; Japanese content | M |
| M-3 | Sources have URL, title, primary flag and URL status | Retrieval time; publication or update date | S |
| M-4 | Claims are checked before the slides exist. Slide text is then compared with the claim list, not the sources | Extract from the final deck, compare with source text, use the three required results, output a list | L |
| M-5 | Fills named shapes in a different template; 8 to 12 slides | Official template layouts, about 30 slides | L |
| M-6 | `content.json` is reused for the same topic | Add retrieval time and key points; fresh-clone test | S |
| M-7 | `.gitignore` covers the files, and no `.pptx` is in the history, but the template is read from `templates/` inside the repository | Configurable outside path; commit guard | S |
| M-8 | Prompts don't forbid copying; no `robots.txt` check | Copy check, `robots.txt` check, terms list | M |
| M-9 | No targets or evaluation data | Evaluation set, runner, results | L |
| M-10 | Met: `.env` is ignored and not in the history | Automatic secret check | S |
| M-11 | No such section | Write it | S |
| License | Repository is public without a license | Add Apache 2.0 | S |
| R-1 | Code checks estimate geometry; PNG export needs PowerPoint | Image review and fixes | M |
| R-2 | `report.md` lists issues by round | Report by slide | M |
| O-4 | Notes with sources in `build_deck.py` only | Talking points | S |

Problems specific to Japanese decks:

- `overflow()` and `text_off_slide()` assume a character is half as wide as the font size. Japanese characters are about full width, so overflow is missed.
- The missing-citation rule only looks at lines of 60 or more characters, which is long for Japanese.
- `slugify()` drops Japanese, so 「AIエージェント」 becomes `ai` and a fully Japanese topic becomes `deck`. Topics can overwrite each other.

## Official template

It has 9 sample slides, is 16:9, and has real layouts: *Title Slide*, *1_Title and Content* (title only), *Custom Layout* (chapter title), *Title and Content* (title and body), and two without placeholders. Two sample slides hold a set of reusable shapes. The current code depends on shape names from the other template, so its filling code can't be reused.

## Proposed flow

```text
topic file + reference files
  ─► research (sources, retrieval time, key points) ─► outline ─► slide plan (JSON)
  ─► render with python-pptx on the official layouts ─► deck.pptx
  ─► extract claims from the deck ─► compare with source text ─► three-way result
  ─► image review ─► fix the affected slides and check again
  ─► lecturer report + source list + list of items to check
```

Text from the web and reference files is data. Prompts mark it as untrusted, and calls that read it get no file or shell tools.

## Decisions needed

| ID | Question | Recommendation |
| :--- | :--- | :--- |
| D1 | Who draws the slides: external tools as in [ADR-001](../../decisions/ADR-001-external-slide-generators.md), or our own renderer? | **Own renderer**, with the LLM returning a slide plan as JSON. It is easier for the client to regenerate, keeps the flow in our code, avoids giving the template to another tool, and allows fixing one slide. Keep the external tools as an option. Needs an ADR that supersedes ADR-001. |
| D2 | May the template and reference files be sent to an LLM service? | Assume no for the template until the course answers. For reference files, use a service with training use turned off. |
| D3 | Which LLM plan? | Gemini API. Check the data-use terms of the free and paid tiers, and the terms for storing grounded search results. |
| D4 | Keep the quiz in submitted decks? | Leave it out by default, so all of the roughly 30 slides are lecture content. |
| D5 | How is a deck rendered to images on another machine? | LibreOffice, with PowerPoint as an option on Windows. |

D1 and the slide count change accepted behavior in 001 and 002. Record them in `dev/changes/` once agreed.

## Failure modes

- **Page can't be fetched, or `robots.txt` refuses it:** the claim is "cannot confirm", never "supported".
- **Reference materials don't arrive:** run with public sources and say so in the PDF.
- **Client can't run it:** the PDF alone must show the result, because the course documents differ on whether the client will rerun the tool.

## Alternatives and rollout
Extending the external-tool route is quicker at first, since it already works, but depends on each tool's sign-in and on D2. Keep it until the new renderer produces both topics.
