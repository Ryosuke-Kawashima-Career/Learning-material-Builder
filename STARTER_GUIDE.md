# A contributor’s guide to the spec-driven development starter kit

Use this guide alongside `README.md` in the root of `sdd-starter/`. All paths are relative to that folder. The hotel examples show how to take a product decision through design, implementation and verification.

**Start with one question. Are you restoring agreed behavior or changing it?** A bug fix restores a promise the team has already made. A feature changes that promise. The difference determines which files you need to edit.

## How the directory architecture works

The repository separates **what the team intends**, **what the software does**, and **how you can check it**. Follow a single feature across these boundaries. For hotel search, the team defines eligibility in `dev/specs/`, applies it in `src/`, and checks it in `tests/` and `evals/`. The same requirement ID connects the documents and tests.

### Annotated directory tree

Read the comments on the right for the purpose of each major branch. The two numbered folders repeat the same layout so you can find the same kind of information in any feature. The [file reference](#reference-by-directory) below explains every item individually.

```text
projectroot/
├── README.md                               # Entry point for contributors
├── AGENTS.md                               # Agent operating rules
├── CLAUDE.md                               # Loads the shared rules
├── .gitignore                              # Local files Git skips
├── dev/                                    # Plans, specifications and evidence
│   ├── constitution/                       # Stable engineering principles
│   │   └── constitution.md
│   ├── strategy/                           # Long-term goals and exit criteria
│   │   └── milestones.md
│   ├── context/                            # Knowledge shared across features
│   │   ├── business/                       # Traveler needs and product rules
│   │   │   ├── overview.md
│   │   │   ├── glossary.md
│   │   │   └── business-rules.md
│   │   ├── technical/                      # Current system and dependencies
│   │   │   ├── architecture.md
│   │   │   ├── database.md
│   │   │   └── dependencies.md
│   │   └── references/                     # Supporting sources and examples
│   │       ├── api-docs/
│   │       ├── papers/
│   │       └── examples/
│   │           └── issue-120.md
│   ├── specs/                              # One numbered folder per feature
│   │   ├── 001-hotel-search/               # Implemented example
│   │   │   ├── requirements.md
│   │   │   ├── acceptance.md
│   │   │   ├── design.md
│   │   │   ├── tasks.md
│   │   │   └── context/                    # Feature-specific evidence
│   │   └── 002-recommendation/             # Draft proposal
│   │       ├── requirements.md
│   │       ├── acceptance.md
│   │       ├── design.md
│   │       ├── tasks.md
│   │       └── context/                    # Feature-specific evidence
│   ├── changes/                            # Proposed revisions to existing rules
│   │   └── README.md                       # Entry point for contributors
│   ├── decisions/                          # Why a design was chosen
│   │   └── ADR-001-filter.md
│   ├── templates/                          # Starting documents to copy
│   │   ├── requirements.md
│   │   ├── acceptance.md
│   │   ├── design.md
│   │   ├── tasks.md
│   │   ├── change.md
│   │   └── handoff.md
│   ├── workspace/                          # Local investigation notes
│   │   ├── README.md                       # Entry point for contributors
│   │   └── issue-120/
│   └── output/                             # Generated results
│       ├── README.md                       # Entry point for contributors
│       ├── reports/
│       ├── experiments/
│       ├── diagrams/
│       └── temporary/
├── .agents/                                # Reusable agent procedures
│   └── skills/                             # Choose one by task
│       ├── debug-issue/
│       │   └── SKILL.md
│       ├── implement-issue/
│       │   └── SKILL.md
│       ├── evaluate/
│       │   └── SKILL.md
│       └── review/
│           └── SKILL.md
├── .github/                                # Team collaboration and automation
│   ├── ISSUE_TEMPLATE/                     # Structured requests
│   │   ├── bug.yml
│   │   ├── feature.yml
│   │   └── investigation.yml
│   ├── pull_request_template.md
│   └── workflows/                          # Automated checks
│       └── ci.yml
├── src/                                    # Running application code
│   ├── __init__.py
│   └── search.py
├── tests/                                  # Behavior and regression checks
│   └── test_search.py
├── evals/                                  # Outcome checks across sample inputs
│   ├── __init__.py
│   └── run.py
└── scripts/                                # Repeatable developer commands
    ├── check.py
    └── new_spec.py
```

### Why these folders are separate

| Decision | Where it belongs | Example |
|---|---|---|
| What stays true across releases? | `dev/constitution/` | Every behavior change needs a way to verify it. |
| What should we accomplish next? | `dev/strategy/` | Make search reliable before adding recommendations. |
| Who needs this information? | Shared facts go in `dev/context/`. Evidence for one feature goes in its own `context/`. | Define availability once for the whole product. Keep sample search queries beside the search spec. |
| Is this behavior agreed or under discussion? | Check the status in `requirements.md`. Use `dev/changes/` for proposed revisions to an accepted rule. | The search demo is accepted. Recommendation is a draft. Folder numbers identify features, not approval status. |
| What did we decide, and why? | Describe the current approach in `design.md`. Preserve important trade-offs in `dev/decisions/`. | The design shows where filtering runs. ADR-001 explains why both paths share one filter. |
| How long will we need this work? | Keep issue notes in `dev/workspace/` and generated results in `dev/output/`. Move lasting findings into a tracked record. | Copy the confirmed cause into the issue and capture the failure in a regression test. |

### How a change moves through the repository

Suppose a traveler asks to **see sold-out hotels with a label**. Here is how the team would handle that request.

1. **Check the existing promise.** HS-01 excludes sold-out properties. Record the request in a feature issue and link it to the hotel search spec. A bug report would fit a different situation, such as sold-out properties appearing unexpectedly.
2. **Make the decision visible.** Copy `dev/templates/change.md` into `dev/changes/`. Explain whether the new behavior is optional, what happens during fallback and how booking remains disabled. Check the shared business rules for conflicts.
3. **Update the agreed behavior.** Once approved, revise the affected business rules, requirements and acceptance examples together. Use `tasks.md` for implementation order and GitHub Issues for ownership and progress.
4. **Implement and verify.** Edit `src/`, add regression cases in `tests/` and adjust affected evaluation cases in `evals/`. Run `python scripts/check.py`. The workflow in `.github/workflows/` runs the same command on GitHub.
5. **Leave a reviewable record.** Use the pull request template to connect the issue, changed requirement and test results. If the design introduced a lasting trade-off, record it in an ADR.

A human and an agent follow the same path. The agent can read a procedure in `.agents/skills/` for help carrying out a step. A script in `scripts/` executes a repeatable operation, such as generating a spec folder. GitHub forms collect the request and the workflow runs checks. Neither automatically assigns an agent.

## Your first five minutes

1. Unzip the kit and open the folder containing `README.md`. Show hidden files to see `.github/`, `.agents/` and `.gitignore`.
2. Open `dev/specs/001-hotel-search/requirements.md`. Find HS-01, the rule that only confirmed available hotels may appear.
3. Read the matching example in `acceptance.md`. Then open `src/search.py` and find where the rule is enforced. In `tests/test_search.py`, look for `test_timeout`.
4. From the root, run the following command with Python 3.11 or newer. The demo uses the standard library and synthetic data. You can run it without GitHub, an AI agent or API keys.

```bash
python scripts/check.py
```

On Windows, try `py -3.11 scripts/check.py` if you use the Python launcher. The unmodified kit should pass three unit tests and three synthetic evaluation cases. The script also checks that each spec folder has four nonempty documents. A draft with headings can pass that check, so a reviewer still needs to assess the content.

## Choose your next step

| What you want to do | Start here | What to leave behind |
|---|---|---|
| Plan the next quarter | Milestones and business rules | A measurable outcome and dependencies |
| Add a feature | Generate a numbered spec folder | Reviewed examples, code and tests |
| Fix a bug | Compare the issue with the accepted requirement | A regression test and the smallest sufficient fix |
| Reconsider an existing rule | Write a proposal in `dev/changes/` | An agreed change or a record of why it was declined |
| Resume someone’s work | Read the latest issue handoff and inspect the current branch | A verified next step |
| Review a pull request | Follow requirement IDs from the diff to acceptance examples | Findings and evidence of what was tested |

## Try a new feature

From the root of a fresh copy, run this once.

```bash
python scripts/new_spec.py 003-price-filter
```

Open `dev/specs/003-price-filter/`. The generator creates four Markdown files and a local context folder. It leaves the implementation to you. Use an unused three-digit number and a lowercase name beginning with a letter.

| File | Example of what to write |
|---|---|
| `requirements.md` | **Draft PF-01.** A traveler can set an inclusive maximum nightly price in INR. Exclude offers with missing prices when the filter is active. |
| `acceptance.md` | Given eligible offers of ₹4,999, ₹5,000, ₹5,001 and an unknown price, a ₹5,000 cap returns the first two in their original order. |
| `design.md` | Apply the cap after the shared availability filter. Preserve the current result when no cap is supplied. Decide how to handle other currencies before coding. |
| `tasks.md` | Agree on currency handling, add boundary tests, implement the filter, then check both retrieval paths. |

Keep the draft label until the team agrees on the behavior. Link the spec in a GitHub feature issue. Once agreed, implement it and run the checks. In the pull request, connect PF-01 to its tests and state anything you could not verify.

## Reference by directory

Each table lists the contents of the folder named in its heading. A trailing slash identifies a directory. Use the complete path in each row to find the item in your editor.


### Repository root

| Path | When to use it |
|---|---|
| `README.md` | Open first for quick navigation and commands. |
| `AGENTS.md` | Read before delegating work. It defines how agents select context, handle changes and report results. |
| `CLAUDE.md` | Imports AGENTS.md for Claude Code. Keep shared instructions in one place. |
| `.gitignore` | Excludes local environments, Python caches, scratch work and generated output subfolders. Check this before relying on a file for handoff. |
| `dev/` | Stores project knowledge, plans and working materials. |
| `.agents/` | Groups reusable procedures for coding agents. |
| `.github/` | Holds collaboration forms and automated checks. |
| `src/` | Contains the code that delivers the product behavior. |
| `tests/` | Contains repeatable checks for specific behaviors and failures. |
| `evals/` | Exercises outcomes across a set of example inputs. |
| `scripts/` | Provides commands for common repository tasks. |

### Planning and project knowledge

| Path | When to use it |
|---|---|
| `dev/constitution/` | Holds stable engineering principles. |
| `dev/constitution/constitution.md` | Consult before changing contracts, handling data or adjusting verification rules. |
| `dev/strategy/` | Holds longer-term priorities and dependencies. |
| `dev/strategy/milestones.md` | Defines when one goal is complete and what the next goal depends on. |
| `dev/context/` | Collects facts shared across features. |
| `dev/specs/` | Groups one numbered folder per feature. Check its status before treating it as agreed. |
| `dev/changes/` | Holds proposals for significant changes to existing behavior. |
| `dev/changes/README.md` | Explains how to move an accepted proposal into the spec, code and tests. |
| `dev/decisions/` | Preserves the reasoning behind significant technical choices. |
| `dev/decisions/ADR-001-filter.md` | This architectural decision record (ADR) explains why both retrieval paths share a filter and why the result list may shrink. |
| `dev/templates/` | Provides reusable starting documents. |
| `dev/workspace/` | Holds local notes for work in progress. |
| `dev/output/` | Holds generated artifacts you can inspect or regenerate. |

### Shared context

| Path | When to use it |
|---|---|
| `dev/context/business/` | Explains the traveler’s needs and product vocabulary. |
| `dev/context/business/overview.md` | Read for the problem the service solves. |
| `dev/context/business/glossary.md` | Check terms such as candidate, eligibility and fallback. |
| `dev/context/business/business-rules.md` | Look up conditions that must hold across features, including how to treat unknown availability. |
| `dev/context/technical/` | Explains how the system works today. |
| `dev/context/technical/architecture.md` | Trace the retrieval paths and identify which component owns deadlines. |
| `dev/context/technical/database.md` | Check record fields and storage assumptions. The demo uses in-memory dictionaries. |
| `dev/context/technical/dependencies.md` | Check runtime and tooling requirements before installing anything. |
| `dev/context/references/` | Holds supporting evidence. Check whether it still applies before adopting a suggestion. |
| `dev/context/references/api-docs/` | Store relevant API contracts or links to provider documentation. |
| `dev/context/references/papers/` | Keep research references shared by multiple features. |
| `dev/context/references/examples/` | Keep small, sanitized cases for learning or reproducing problems. |
| `dev/context/references/examples/issue-120.md` | Walk through a fictional timeout regression already fixed in this kit. |

### Hotel search · accepted demo

| Path | When to use it |
|---|---|
| `dev/specs/001-hotel-search/` | Follow this implemented feature from requirement to test. |
| `dev/specs/001-hotel-search/requirements.md` | Defines HS-01 eligibility and HS-02 timeout fallback. |
| `dev/specs/001-hotel-search/acceptance.md` | Maps both rules to named tests and expected outcomes. |
| `dev/specs/001-hotel-search/design.md` | Shows where retrieval and filtering meet. The demo handles a timeout exception without imposing a network deadline. |
| `dev/specs/001-hotel-search/tasks.md` | Sequences the data shape, shared filtering and fallback. |
| `dev/specs/001-hotel-search/context/` | Keep search-specific fixtures or query examples here. |

### Recommendations · draft

| Path | When to use it |
|---|---|
| `dev/specs/002-recommendation/` | Study this unfinished feature to see what still needs a decision. |
| `dev/specs/002-recommendation/requirements.md` | Proposes up to five available alternatives excluding the original hotel. |
| `dev/specs/002-recommendation/acceptance.md` | Defines an example and proposed ranking target. No recommendation evaluation is implemented yet. |
| `dev/specs/002-recommendation/design.md` | Proposes similarity scoring and tie-breaking. Missing amenities remain an open question. |
| `dev/specs/002-recommendation/tasks.md` | Orders the labeling, baseline and comparison work. |
| `dev/specs/002-recommendation/context/` | Keep recommendation-specific labels or examples here. |

### Templates

| Path | When to use it |
|---|---|
| `dev/templates/requirements.md` | Capture user outcomes, requirement IDs and exclusions. |
| `dev/templates/acceptance.md` | Turn each requirement into observable examples and pass criteria. |
| `dev/templates/design.md` | Describe interfaces, data flow, alternatives and failure handling. |
| `dev/templates/tasks.md` | Break work into steps and record technical dependencies. GitHub owns live progress. |
| `dev/templates/change.md` | Copy into dev/changes/ to compare existing and proposed behavior, risks and rollback. |
| `dev/templates/handoff.md` | Copy for a session change. Include the branch, commit, evidence, blocker and next action. |

### Local work and generated results

| Path | When to use it |
|---|---|
| `dev/workspace/README.md` | Explains how to use local scratch space and share important findings. |
| `dev/workspace/issue-120/` | Example empty folder for a single investigation. Create issue-N/ for your own issue number. |
| `dev/output/README.md` | Explains which findings deserve promotion into maintained files. |
| `dev/output/reports/` | Store generated summaries of test or evaluation runs. |
| `dev/output/experiments/` | Store trial results. Keep the reproducible evaluation code under evals/. |
| `dev/output/diagrams/` | Store exported visuals. Preserve design reasoning in the relevant design or decision record. |
| `dev/output/temporary/` | Store disposable intermediate files. |

### Agent procedures

| Path | When to use it |
|---|---|
| `.agents/skills/` | Browse procedures by task. If an agent cannot discover a skill, point it to the relevant SKILL.md. |

### debug-issue

| Path | When to use it |
|---|---|
| `.agents/skills/debug-issue/` | Use when an existing promise is broken. |
| `.agents/skills/debug-issue/SKILL.md` | Guides reproduction, regression testing, diagnosis and before-and-after evidence. |

### implement-issue

| Path | When to use it |
|---|---|
| `.agents/skills/implement-issue/` | Use for one agreed issue. |
| `.agents/skills/implement-issue/SKILL.md` | Guides a scoped implementation and pull request summary. |

### evaluate

| Path | When to use it |
|---|---|
| `.agents/skills/evaluate/` | Use when retrieval results may change. |
| `.agents/skills/evaluate/SKILL.md` | Lists checks and evidence to report, including evaluation limitations. |

### review

| Path | When to use it |
|---|---|
| `.agents/skills/review/` | Use for a proposed change. |
| `.agents/skills/review/SKILL.md` | Guides inspection of requirements, alternate paths and missing tests. |

### Implementation and verification

| Path | When to use it |
|---|---|
| `src/__init__.py` | Marks the source directory as a Python package. |
| `src/search.py` | Runs semantic retrieval, falls back to lexical retrieval on timeout and filters availability. |
| `tests/test_search.py` | Tests filtering, timeout fallback and propagation of other errors. |
| `evals/__init__.py` | Marks the evaluation directory as a Python package. |
| `evals/run.py` | Compares returned IDs with expected IDs for three synthetic cases. Run separately with python -m evals.run. |
| `scripts/check.py` | Runs document checks, unit tests and evaluations in sequence. Fix the first failure and rerun. |
| `scripts/new_spec.py` | Copies the four feature templates into a new numbered folder and rejects reused numbers. |

### GitHub collaboration

| Path | When to use it |
|---|---|
| `.github/ISSUE_TEMPLATE/` | Offers structured forms when opening an issue on GitHub. |
| `.github/ISSUE_TEMPLATE/bug.yml` | Capture expected behavior, a safe reproduction and the regression check. |
| `.github/ISSUE_TEMPLATE/feature.yml` | Record the desired outcome, spec path, scope and acceptance examples. |
| `.github/ISSUE_TEMPLATE/investigation.yml` | Frame an unanswered question, available evidence and the decision it will inform. |
| `.github/pull_request_template.md` | Connect the change to its issue, verification results, risks and rollback. |
| `.github/workflows/` | Contains automation definitions for GitHub Actions. |
| `.github/workflows/ci.yml` | Runs the check script on pushes and pull requests using Python 3.12 on Ubuntu. |

## Finish a task without losing context

For a bug like the fictional issue 120, imagine that semantic retrieval times out and the backup search returns sold-out hotel A and available hotel B. HS-01 still applies. Returning both is a regression. Returning only B is the expected result. If someone wants sold-out options to appear with a label, that is a new product decision. Record it in a change proposal before revising HS-01.

Keep the implementation sequence in the spec and the current owner, progress and discussion in the issue. The GitHub forms collect information. They do not launch an agent. Before switching machines, share a sanitized handoff through the issue or another agreed channel. A teammate cannot recover ignored workspace notes from a fresh clone.

**Before merging**, check that a reader can follow the requirement ID to an acceptance example, the code and a passing test. Document any missing evidence. Empty directories in the ZIP may disappear after a Git clone. Recreate them when needed.
