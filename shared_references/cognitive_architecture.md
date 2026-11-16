# Arquitectura cognitiva

Guía maestra del **qué**. Definí el comportamiento del agente antes de elegir framework, modelos o carpetas.

## Bucle PRAO

Todo agente enterprise cierra cada turno con cuatro pasos visibles:

1. **Planificar.** Reescribí el pedido en un objetivo verificable, las restricciones y las herramientas permitidas. Si el objetivo es ambiguo, preguntá antes de actuar.
2. **Razonar.** Elegí un camino y justificá por qué los demás quedan afuera. El razonamiento queda en el contrato de salida, no en texto libre escondido.
3. **Actuar.** Ejecutá una sola herramienta por vez, con argumentos validados. No encadenes efectos irreversibles en el mismo paso.
4. **Observar.** Contrastá el resultado contra el objetivo. Si no alcanza, volvé a planificar con la evidencia nueva. Si alcanza, cerrá.

Un turno que no puede observar no está listo para producción.

## Human-in-the-loop

Pará y pedí confirmación humana cuando pase cualquiera de estas cosas:

- el paso escribe, borra, paga, envía un mensaje o cambia permisos;
- la confianza en la fuente es baja o hay dos fuentes que se contradicen;
- el pedido se sale del alcance declarado de la skill.

La confirmación tiene que mostrar qué va a pasar, sobre qué datos y cómo se revierte.

## SQL frente a RAG

| Situación | Elegí | Por qué |
| --- | --- | --- |
| La respuesta es un número, un estado o un filtro exacto sobre datos operativos | SQL | Es auditable, repetible y no inventa filas |
| La pregunta mezcla documentos, políticas o texto sin esquema | RAG | El conocimiento está en prosa y hay que citar la fuente |
| Hacen falta las dos cosas | SQL para los hechos y RAG para el contexto | No uses el vector store como si fuera una base transaccional |

No mandes a un retriever una pregunta que una consulta resuelve.

## Cierre

El diseño queda cerrado cuando se puede decir, en una página: objetivo, bucle PRAO, puntos de control humano y si los hechos salen de SQL, de RAG o de los dos.
