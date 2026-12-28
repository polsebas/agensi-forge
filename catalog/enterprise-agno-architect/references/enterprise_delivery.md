# Enterprise Delivery

Skill-specific checklist. The master guides live in the injected references. Use this list to close the design.

- [ ] State the objective in one sentence and name the B2B user.
- [ ] Give the PRAO loop an explicit observe step.
- [ ] Route irreversible steps through Human-in-the-Loop.
- [ ] Justify whether facts come from SQL, RAG, or both.
- [ ] Model inputs and outputs with Pydantic, and set temperature to 0.0 in production.
- [ ] Write a BDD scenario that a test can assert without reading private code.
