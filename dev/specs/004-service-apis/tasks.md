# tasks

**Draft.** Don't start until the open questions in [requirements.md](requirements.md) are settled.

## Technical sequence and dependencies

0. Define the shared schemas and converters for today's `content.json`.
1. Move the code into libraries that use the schemas. Depends on 0.
2. Wrap the libraries in APIs and add jobs. Depends on 1.
3. Add the studio service. Depends on 2.
4. Move the GUI to the studio API. Depends on 3.
5. Package for reuse: Python client, Dockerfiles and a README per service.

## Linked issues for live status
None yet.
