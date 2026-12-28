"""Operational checklist for the enterprise-agno-architect skill."""

from __future__ import annotations

CHECKS = (
    "Agent objective and B2B user",
    "PRAO loop with an observe step",
    "Human-in-the-Loop on irreversible decisions",
    "SQL versus RAG, justified",
    "Pydantic contracts and temperature 0.0",
    "BDD scenario that a test can assert",
)


def main() -> None:
    print("Enterprise Agno Architect checklist")
    for index, item in enumerate(CHECKS, start=1):
        print(f"{index}. {item}")


if __name__ == "__main__":
    main()
