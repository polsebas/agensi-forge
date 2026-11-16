"""Escáner de estructura, frontmatter y secretos antes de empaquetar."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from src.schemas import KEBAB_CASE, SkillFrontmatter, SkillManifest, parse_frontmatter

FORBIDDEN_DIRECTORIES = frozenset({".git", "__pycache__"})
SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"sk-[A-Za-z0-9_\-]{12,}"), "clave de API"),
    (re.compile(r"Nexo Agents"), "referencia a código propietario"),
    (re.compile(r"credenciales internas", re.IGNORECASE), "credenciales internas"),
)


class SecretLeakError(Exception):
    """Hallazgo del escáner. El mensaje incluye archivo, línea y texto exacto."""

    def __init__(self, relative_path: str, line_number: int, line: str, reason: str) -> None:
        self.relative_path = relative_path
        self.line_number = line_number
        self.line = line
        self.reason = reason
        super().__init__(f"{reason} en {relative_path}:{line_number}: {line.rstrip()}")


@dataclass(frozen=True)
class ValidatedSkill:
    """Skill que ya pasó frontmatter, manifest y escaneo de secretos."""

    skill_dir: Path
    frontmatter: SkillFrontmatter
    manifest: SkillManifest
    skill_markdown: str
    shared_files: tuple[Path, ...]


def validate_named(skill_name: str, root: Path) -> ValidatedSkill:
    """Valida `catalog/<skill_name>` dentro de la raíz del monorepo."""
    if not KEBAB_CASE.fullmatch(skill_name):
        raise ValueError(f"Nombre de skill inválido: {skill_name!r}. Usá kebab-case.")
    root = root.resolve()
    skill_dir = root / "catalog" / skill_name
    if not skill_dir.is_dir():
        raise FileNotFoundError(f"No existe catalog/{skill_name}")
    shared_dir = root / "shared_references"
    if not shared_dir.is_dir():
        raise FileNotFoundError(f"No existe shared_references/ en {root}")
    return validate_skill(skill_dir, shared_dir)


def validate_skill(skill_dir: Path, shared_dir: Path) -> ValidatedSkill:
    """Valida una skill ya ubicada en disco.

    `ValidationError` de Pydantic se propaga tal cual cuando el frontmatter
    o el manifest no cumplen el contrato.
    """
    skill_dir = skill_dir.resolve()
    shared_dir = shared_dir.resolve()
    skill_path = skill_dir / "SKILL.md"
    manifest_path = skill_dir / "manifest.json"
    if not skill_path.is_file():
        raise FileNotFoundError(f"Falta SKILL.md en {skill_dir}")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Falta manifest.json en {skill_dir}")

    skill_markdown = skill_path.read_text(encoding="utf-8-sig")
    frontmatter = parse_frontmatter(skill_markdown)
    if frontmatter.name != skill_dir.name:
        raise ValueError(
            f"El name del frontmatter ({frontmatter.name}) no coincide con el directorio ({skill_dir.name})"
        )

    manifest = SkillManifest.model_validate(
        json.loads(manifest_path.read_text(encoding="utf-8"))
    )
    if manifest.name is not None and manifest.name != skill_dir.name:
        raise ValueError(
            f"El name del manifest ({manifest.name}) no coincide con el directorio ({skill_dir.name})"
        )
    scan_tree(skill_dir)

    shared_files = _resolve_shared_files(manifest, shared_dir)
    for shared in shared_files:
        scan_file(shared, shared_dir)

    return ValidatedSkill(
        skill_dir=skill_dir,
        frontmatter=frontmatter,
        manifest=manifest,
        skill_markdown=skill_markdown,
        shared_files=shared_files,
    )


def scan_tree(root: Path) -> None:
    """Recorre un árbol y aborta en el primer archivo o directorio prohibido."""
    root = root.resolve()
    for current, dirnames, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        for dirname in dirnames:
            if dirname in FORBIDDEN_DIRECTORIES:
                relative = (current_path / dirname).relative_to(root).as_posix()
                raise SecretLeakError(relative, 1, dirname, "directorio prohibido")
        for filename in filenames:
            scan_file(current_path / filename, root)


def scan_file(path: Path, root: Path) -> None:
    """Escanea un archivo. `root` define la ruta relativa que se imprime."""
    resolved_root = root.resolve()
    resolved = path.resolve()
    if resolved != resolved_root and resolved_root not in resolved.parents:
        raise SecretLeakError(path.name, 1, path.name, "archivo fuera del árbol permitido")

    relative = path.relative_to(root).as_posix()
    if _is_env_file(path.name):
        raise SecretLeakError(relative, 1, _first_line(path), "archivo .env prohibido")

    text = path.read_bytes().decode("utf-8", errors="replace")
    for line_number, line in enumerate(text.splitlines(), start=1):
        for pattern, reason in SECRET_PATTERNS:
            if pattern.search(line):
                raise SecretLeakError(relative, line_number, line, reason)


def _resolve_shared_files(manifest: SkillManifest, shared_dir: Path) -> tuple[Path, ...]:
    files: list[Path] = []
    for name in manifest.shared_references:
        candidate = shared_dir / name
        try:
            candidate.resolve().relative_to(shared_dir)
        except ValueError as exc:
            raise ValueError(f"La referencia {name} se sale de shared_references/") from exc
        if not candidate.is_file():
            raise FileNotFoundError(
                f"No existe shared_references/{name}, declarada en el manifest."
            )
        files.append(candidate)
    return tuple(files)


def _is_env_file(name: str) -> bool:
    return name == ".env" or name.startswith(".env.")


def _first_line(path: Path) -> str:
    text = path.read_bytes().decode("utf-8", errors="replace")
    lines = text.splitlines()
    return lines[0] if lines else ""
