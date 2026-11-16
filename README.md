# Agensi Forge

CLI en Python para crear, validar y empaquetar Skills del marketplace [Agensi.io](https://agensi.io). Las guías maestras viven una sola vez en `shared_references/` y el build las inyecta en el `.zip` de cada skill.

## Requisitos

- Python 3.11 o superior
- [uv](https://docs.astral.sh/uv/)

## Puesta en marcha

```bash
uv sync --group dev
uv run agensi --help
```

## Layout

```text
agensi-forge/
├── shared_references/     # Guías maestras, fuente única
├── catalog/               # Una carpeta por skill
├── src/                   # CLI: schemas, validator, builder, checkout
├── dist/                  # Zips listos para subir (gitignored)
└── tests/
```

Cada skill en `catalog/<nombre>/` tiene `manifest.json`, `SKILL.md`, `scripts/` y `references/`.

## Comandos

Crear una skill:

```bash
uv run agensi new mi-skill \
  --description "Texto de conversión, entre 20 y 300 caracteres." \
  --price 99 \
  --tags agno,b2b \
  --github https://github.com/polsebas/Agentes_IA \
  --linkedin https://linkedin.com/in/pablomereles
```

Validar sin generar el zip:

```bash
uv run agensi validate enterprise-agno-architect
```

Empaquetar:

```bash
uv run agensi build enterprise-agno-architect
```

El zip queda en `dist/<nombre>-v<version>.zip`. `SKILL.md` entra en la raíz del archivo, sin carpeta padre. El manifest declara qué archivos de `shared_references/` se copian a `references/`. El pie de firma, con GitHub y LinkedIn, se agrega solo en la copia compilada.

## Reglas del paquete

- `name` del frontmatter en kebab-case, igual al nombre de la carpeta.
- `description` de 20 a 300 caracteres.
- El zip no puede pasar los 50 MB. El build corta si supera los 48 MB.
- El validador aborta ante un `.env`, una clave `sk-...`, `__pycache__`, `.git` o una referencia a código propietario de producción.
- `shared_references` acepta solo nombres de archivo, sin rutas.

## Manifest

```json
{
  "name": "enterprise-agno-architect",
  "version": "1.0.0",
  "price": 99,
  "tags": ["agno", "b2b", "architecture", "sdd"],
  "github_url": "https://github.com/polsebas/Agentes_IA",
  "linkedin_url": "https://linkedin.com/in/pablomereles",
  "shared_references": [
    "cognitive_architecture.md",
    "agno_environment.md"
  ]
}
```

`price` es el precio sugerido en USD. Para cobrar con Stripe tiene que ser al menos 0.50.

## Checkout

El cobro es un pago único con Stripe Checkout hospedado. La página de éxito no entrega el producto: la confirmación llega por el webhook.

```bash
export STRIPE_API_KEY="rk_test_..."
export STRIPE_WEBHOOK_SECRET="whsec_..."

uv run agensi checkout session enterprise-agno-architect
uv run agensi checkout serve
```

En otra terminal, para reenviar eventos al servidor local:

```bash
stripe listen --forward-to localhost:4242/webhook
```

`checkout serve` escucha en `http://127.0.0.1:4242/`. Usá una clave restringida de sandbox (`rk_`). No la dejes en el repositorio.

## Skill semilla

`catalog/enterprise-agno-architect/` empaqueta el Sistema de Documentación Dual: arquitectura cognitiva (PRAO, Human-in-the-Loop, SQL vs RAG) y el entorno Agno (FastAPI async, Pydantic, temperatura 0.0).

## Tests

```bash
uv run pytest
```

La especificación del empaquetador está en `docs/specs/spec_agensi_packager.md`.
