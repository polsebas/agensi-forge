# Agno Environment

Master guide for the **how**. Implement the behavior defined in the cognitive architecture with this stack.

## Agno

- Assign one agent one responsibility. If two objectives appear, split them into two agents and a coordinator.
- Keep tools small, with an operational docstring and typed arguments.
- Cite these guides from the system Prompt. Do not copy another product's policies into the Prompt.

## FastAPI async

- Make the endpoint that starts the agent `async`. Do not block the event loop with synchronous I/O.
- Pass the time limit and the run identifier in the request, not in global variables.
- Map domain errors to explicit HTTP responses. A 200 with error text is not a contract.

## Pydantic

- Model every agent input and output as a Pydantic v2 model.
- Validate at the boundary. Do not reparse loose dictionaries inside the agent.
- Give optional fields an explicit default. A missing field and an empty field do not mean the same thing.

## Temperature 0.0

- Set temperature to `0.0` in production. Enforce repeatability.
- If a use case needs variable prose, isolate it in a step that does not decide actions.
- Record model, temperature, and Prompt version in the run result.

## Minimum layout

```text
app/
├── main.py            # FastAPI async
├── agents/            # Agno definitions
├── contracts/         # Pydantic models
└── tools/             # tools with bounded effects
```
