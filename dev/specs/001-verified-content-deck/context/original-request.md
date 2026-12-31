> **Historical record**, copied from `dev_old/specs/specs_material_builder.md`. Paths and status are as they were when written. The files one level up are current.

# Learning Material Builder

## Project

Development of a tool to support creating lecture materials — a system that takes a lecture topic and reference materials, performs research, fact-checking, and slide generation, and produces a draft that instructors can review, edit, and use.

## Issues

**Issue 1: Burden of research and updates**
Because technology evolves rapidly, instructors have to re-research the latest trends and primary sources every year to update their materials.

**Issue 2: Verifying content accuracy**
Instructors have to verify factual accuracy one item at a time. Drafts produced by generative AI often contain plausible-sounding errors.

**Issue 3: Workload of slide creation**
Creating slides and diagrams that match a template and adjusting their layouts is time-consuming.

## Acceptance Criteria

- Execute the entire workflow from research to `.pptx` generation as a single end-to-end process.
- Support two different topics using the same mechanism.
- Prioritize primary sources, and record and verify citations/sources.
- Generate editable slides using the provided template.
- Allow regeneration by following the instructions in the README.
