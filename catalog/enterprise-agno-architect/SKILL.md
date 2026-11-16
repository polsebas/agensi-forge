---
name: enterprise-agno-architect
description: "Diseñá agentes enterprise con Agno usando el Sistema de Documentación Dual: arquitectura PRAO, HitL y el stack async de producción."
---

# Enterprise Agno Architect

Usá esta skill cuando haya que diseñar, revisar o empaquetar un agente de producción sobre Agno.

## Cómo trabajar

1. Leé `references/cognitive_architecture.md` para fijar el **qué**: bucle PRAO, puntos de Human-in-the-Loop y cuándo conviene SQL frente a RAG.
2. Leé `references/agno_environment.md` para fijar el **cómo**: Agno, FastAPI async, modelos Pydantic y temperatura 0.0.
3. Completá `references/enterprise_delivery.md` antes de dar por cerrado el diseño.
4. Si hace falta una spec nueva, partí de la plantilla Given/When/Then. No la inyectes en este paquete salvo que el manifest la declare.
5. No inventes secretos, no copies archivos de entorno y no metas código de otro producto en el prompt.

## Entregable

Devolvé una propuesta con: objetivo del agente, herramientas, contratos Pydantic, puntos de control humano y un escenario BDD Given/When/Then.
