# Entorno Agno

Guía maestra del **cómo**. El comportamiento definido en la arquitectura cognitiva se implementa con este stack.

## Agno

- Un agente, una responsabilidad. Si aparecen dos objetivos, partí en dos agentes y un coordinador.
- Las herramientas son funciones chicas, con docstring operativo y argumentos tipados.
- El system prompt cita estas guías. No copies políticas de otro producto adentro del prompt.

## FastAPI async

- El endpoint que dispara al agente es `async` y no bloquea el event loop con I/O sincrónico.
- El límite de tiempo y el identificador de corrida viajan en el request, no en variables globales.
- Los errores de dominio se traducen a respuestas HTTP explícitas. Un 200 con texto de error no es un contrato.

## Pydantic

- Cada entrada y cada salida del agente es un modelo Pydantic v2.
- Validá en el borde. Adentro del agente no reparsees diccionarios sueltos.
- Los campos opcionales tienen default explícito. Un campo ausente y un campo vacío no significan lo mismo.

## Temperatura 0.0

- En producción la temperatura queda en `0.0`. Buscamos repetibilidad, no variación creativa.
- Si un caso de uso necesita prosa variable, aislalo en un paso que no decida acciones.
- Registrá modelo, temperatura y versión del prompt en el resultado de la corrida.

## Layout mínimo

```text
app/
├── main.py            # FastAPI async
├── agents/            # definición Agno
├── contracts/         # modelos Pydantic
└── tools/             # herramientas con efectos acotados
```
