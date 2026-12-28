---
name: enterprise-agno-architect
description: "Design enterprise Agno agents with the Dual Documentation System: PRAO architecture, Human-in-the-Loop, and the production async stack."
---

# Enterprise Agno Architect

Use this skill to design, review, or package a production agent on Agno.

## How to work

1. Read `references/cognitive_architecture.md` to fix the **what**: the PRAO loop, Human-in-the-Loop checkpoints, and when SQL is the right choice over RAG.
2. Read `references/agno_environment.md` to fix the **how**: Agno, FastAPI async, Pydantic models, and temperature 0.0.
3. Complete `references/enterprise_delivery.md` before you close the design.
4. If a new spec is required, start from the Given/When/Then template. Inject that template into this package only when the manifest declares it.
5. Do not invent secrets, do not copy environment files, and do not place another product's code in the Prompt.

## Deliverable

Return a proposal with: agent objective, tools, Pydantic contracts, Human-in-the-Loop checkpoints, and a BDD Given/When/Then scenario.
