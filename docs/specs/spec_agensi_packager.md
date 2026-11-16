# Project Specification: Agensi Skill Packager (`agensi-forge`)

## 1. System Objective

Build a Python monorepo and CLI that owns the full lifecycle of Skills published on the Agensi.io marketplace for agents such as Cursor, Claude Code, and Codex. Cover creation, shared-reference injection, security validation, size audit, and `.zip` packaging.

## 2. Monorepo Architecture (Separation of Concerns)

Reuse the master guides (Dual Documentation System) across Skills. Do not duplicate those files by hand.

```text
agensi-forge/
├── shared_references/              # Single source of truth (master guides)
│   ├── cognitive_architecture.md   # The "What": PRAO (Perceive -> Reason -> Act -> Observe), Human-in-the-Loop, SQL vs RAG
│   ├── agno_environment.md         # The "How": Agno, FastAPI async, Pydantic, Temp 0.0
│   └── bdd_spec_template.md        # Given/When/Then template for Spec-Driven Development (SDD)
├── catalog/                        # Catalog of individual Skills
│   ├── enterprise-agno-architect/
│   │   ├── manifest.json           # Build configuration, price, and dependencies
│   │   ├── SKILL.md                # Root instructions with YAML Frontmatter
│   │   ├── scripts/                # Skill helper scripts
│   │   └── references/             # Skill-specific references
│   └── b2b-apollo-prospector/
│       └── ...
├── src/                            # Packager CLI engine
│   ├── schemas.py                  # Pydantic v2 models for Frontmatter and Manifest
│   ├── validator.py                # Scanner for secrets, structure, and limits
│   └── builder.py                  # `.zip` package compiler
├── dist/                           # Upload-ready `.zip` output (listed in .gitignore)
└── tests/                          # Pytest package-validation tests
```

## 3. Business Rules and Invariants (Agensi Constraints)

- **Enforce the zip root.** Place `SKILL.md` at the root of every `.zip` written to `dist/`. Reject an archive that nests `SKILL.md` inside a parent folder.
- **Validate Frontmatter.** Open `SKILL.md` with a valid YAML Frontmatter block and validate it with Pydantic. Require these fields:
  - `name`: kebab-case string (example: `enterprise-agno-architect`).
  - `description`: concise, conversion-oriented string, 20 to 300 characters.
- **Reject oversized packages.** Keep the resulting `.zip` at or below 50 MB. Fail the build when the package exceeds 48 MB (safety margin).
- **Prevent IP and secret leakage (Security Scan).** Abort packaging when the validator detects `.env` files, API keys (`sk-...`), `__pycache__`, `.git`, or references to proprietary production code (`Nexo Agents`, internal credentials).
- **Inject the Call-to-Action (Lead Magnet).** Append a standard author footer to each compiled `SKILL.md`. Include the author's GitHub and LinkedIn links to capture B2B traffic.

## 4. Acceptance Scenarios (BDD — Given / When / Then)

**Scenario 1: Successful packaging with shared-reference injection**

GIVEN a Skill at `catalog/enterprise-agno-architect` whose `manifest.json` requires `cognitive_architecture.md` and `agno_environment.md` from `shared_references/`

WHEN you run `uv run agensi build enterprise-agno-architect`

THEN accept the `SKILL.md` Frontmatter with Pydantic, copy the shared references into the zip `references/` folder, append the author footer, and write `dist/enterprise-agno-architect-v1.0.0.zip` with `SKILL.md` at the archive root and a size under 50 MB.

**Scenario 2: Block on invalid or missing Frontmatter**

GIVEN a `SKILL.md` whose YAML Frontmatter omits `description`

WHEN you run `uv run agensi validate <skill_name>` or `build`

THEN raise a Pydantic `ValidationError` that names the missing field and abort `.zip` generation.

**Scenario 3: Block on secrets or forbidden files**

GIVEN a script under `catalog/<skill>/scripts/` that contains a hardcoded token, or a `.env` file

WHEN you run `build`

THEN abort the build and print the exact line of the finding before creating the `.zip`.
