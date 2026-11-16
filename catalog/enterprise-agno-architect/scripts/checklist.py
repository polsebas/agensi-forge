"""Checklist operativa de la skill enterprise-agno-architect."""

from __future__ import annotations

CHECKS = (
    "Objetivo del agente y usuario B2B",
    "Bucle PRAO con punto de observación",
    "Human-in-the-loop en decisiones irreversibles",
    "SQL frente a RAG justificado",
    "Contratos Pydantic y temperatura 0.0",
    "Escenario BDD afirmable con un test",
)


def main() -> None:
    print("Checklist Enterprise Agno Architect")
    for index, item in enumerate(CHECKS, start=1):
        print(f"{index}. {item}")


if __name__ == "__main__":
    main()
