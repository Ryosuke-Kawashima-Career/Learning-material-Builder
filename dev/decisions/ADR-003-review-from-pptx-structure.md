# ADR-003 · Review text and geometry, not rendered images

**Status:** Implemented. Recorded from the earlier plans.

**Context.** The review was planned without a slide renderer, because LibreOffice wasn't installed. PowerPoint was later found to be available and is used for the GUI preview.

**Decision.** Code checks read the `.pptx` directly: slide count, estimated overflow, off-slide text, fonts, citations and quiz text. Gemini separately checks the meaning of the slide text against the facts.

**Consequences.**
- Code checks are fast, free and work without PowerPoint.
- Overflow is an estimate. Small text spills, overlaps with decoration and mostly empty slides get through.

**Revisit** when adding an image-based design review. Exporting slides to PNG already works in `preview.py`.
