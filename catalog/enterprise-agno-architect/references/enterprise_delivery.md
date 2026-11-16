# Entrega enterprise

Checklist propia de esta skill. Las guías maestras viven en las referencias inyectadas; esto es el cierre del diseño.

- [ ] El objetivo cabe en una frase y tiene un usuario B2B identificable.
- [ ] El bucle PRAO tiene un punto de observación explícito.
- [ ] Los pasos irreversibles pasan por Human-in-the-Loop.
- [ ] Está justificado si los hechos salen de SQL, de RAG o de los dos.
- [ ] Entradas y salidas son modelos Pydantic, con temperatura 0.0 en producción.
- [ ] Hay un escenario BDD que un test puede afirmar sin leer código privado.
