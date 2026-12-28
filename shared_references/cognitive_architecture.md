# Cognitive Architecture

Master guide for the **what**. Define agent behavior before you choose a framework, models, or folders.

## PRAO Loop

Every enterprise agent closes each turn with four visible steps:

1. **Plan.** Rewrite the request as a verifiable objective, the constraints, and the allowed tools. If the objective is ambiguous, ask before you act.
2. **Reason.** Choose one path and justify why the others stay out. Keep the reasoning in the output contract, not in hidden free text.
3. **Act.** Execute one tool at a time, with validated arguments. Do not chain irreversible effects in the same step.
4. **Observe.** Compare the result against the objective. If it falls short, plan again with the new evidence. If it meets the objective, close.

A turn that cannot observe is not ready for production.

## Human-in-the-Loop

Stop and request human confirmation when any of these conditions hold:

- the step writes, deletes, pays, sends a message, or changes permissions;
- source confidence is low, or two sources contradict each other;
- the request leaves the declared scope of the skill.

The confirmation must show what will happen, which data it touches, and how to reverse it.

## SQL versus RAG

| Situation | Choose | Why |
| --- | --- | --- |
| The answer is a number, a status, or an exact filter over operational data | SQL | Auditable, repeatable, and does not invent rows |
| The question mixes documents, policies, or unstructured text | RAG | The knowledge lives in prose. Cite the source |
| Both are required | SQL for facts and RAG for context | Do not treat the vector store as a transactional database |

Do not send a retriever a question that a query resolves.

## Close

Close the design when one page can state: objective, PRAO loop, Human-in-the-Loop checkpoints, and whether facts come from SQL, RAG, or both.
