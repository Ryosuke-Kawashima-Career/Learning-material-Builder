# design

## Interfaces and data flow

`uv run build_deck.py --topic "..." [--mock] [--out DIR] [--model NAME]`

```text
topic ─► research notes ─► section JSON ─► shorten ─► URL check ─► fact-check ─► deck.pptx + sources.md + content.json
         Gemini + Search   Gemini          Gemini     httpx        Gemini + Search
```

- `research()` returns the content. `studio.py` reuses it; see [002](../002-slide-studio/design.md).
- `build_pptx()` fills nine template slides in place and deletes the others. Text goes into the first run of each paragraph to keep its style.
- Template slides used: 1 cover, 2 agenda, 4 intro, 5 key points, 6 details, 7 why it matters, 9 comparison, 13 summary, 14 closing.
- `LIMITS` holds the character limit of each field.
- Data shapes are in [database.md](../../context/technical/database.md).

## Failure modes

| Failure | Behavior |
| :--- | :--- |
| Gemini answers without searching | Up to 3 attempts, then continue with a warning |
| Invalid JSON | Up to 3 attempts, then an error |
| Wrong content structure | 2 attempts, then stop |
| Text too long | Up to 2 shortening passes, then a warning |
| API key missing | Stop with a message |

## Alternatives and rollout
Research and JSON are separate calls; see [ADR-002](../../decisions/ADR-002-separate-search-and-json-calls.md). Cloning slides was rejected because all the design sits on the sample slides and reuse in place is simpler.
