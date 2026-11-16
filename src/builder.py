"""Compila una skill del catálogo en un zip listo para el marketplace."""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

from src.validator import ValidatedSkill, validate_named

SAFETY_LIMIT_BYTES = 48 * 1024 * 1024
HARD_LIMIT_BYTES = 50 * 1024 * 1024
FOOTER_MARKER = "<!-- agensi:author-footer -->"
EXCLUDED_FROM_ZIP = frozenset({"SKILL.md", "manifest.json"})


class PackageTooLargeError(Exception):
    """El zip superó el margen de 48 MB (el tope duro del marketplace es 50 MB)."""

    def __init__(self, size: int, limit: int) -> None:
        self.size = size
        self.limit = limit
        super().__init__(
            f"El paquete pesa {size} bytes y supera el margen de {limit} bytes "
            f"(tope duro {HARD_LIMIT_BYTES} bytes, 50 MB)."
        )


class ReferenceCollisionError(ValueError):
    """Una referencia compartida pisa un archivo propio de la skill."""


def build_skill(
    skill_name: str,
    *,
    root: Path,
    dist_dir: Path | None = None,
    max_bytes: int = SAFETY_LIMIT_BYTES,
) -> Path:
    """Valida, inyecta referencias y escribe `dist/<skill>-v<version>.zip`.

    `SKILL.md` queda en la raíz del zip, sin carpeta padre. El archivo de
    origen no se modifica: el pie de firma vive solo en la copia compilada.
    Si el zip excede el margen, se borra y no queda artefacto en `dist/`.
    """
    limit = _effective_limit(max_bytes)
    validated = validate_named(skill_name, root)
    output_dir = (dist_dir or (root / "dist")).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    archive_name = f"{validated.frontmatter.name}-v{validated.manifest.version}.zip"
    destination = output_dir / archive_name
    partial = output_dir / f".{archive_name}.partial"

    try:
        with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            _populate(archive, validated)
        size = partial.stat().st_size
        if size > limit or size > HARD_LIMIT_BYTES:
            raise PackageTooLargeError(size, limit)
        partial.replace(destination)
    except Exception:
        if partial.exists():
            partial.unlink()
        raise
    return destination


def compile_skill_markdown(source: str, manifest_footer: str) -> str:
    """Anexa el pie de firma si el fuente todavía no lo trae."""
    if FOOTER_MARKER in source:
        return source if source.endswith("\n") else f"{source}\n"
    return f"{source.rstrip()}\n\n{manifest_footer}"


def render_footer(validated: ValidatedSkill) -> str:
    """Pie de firma B2B con los enlaces declarados en el manifest."""
    manifest = validated.manifest
    lines = [
        FOOTER_MARKER,
        "",
        "---",
        "",
        "## Sigamos la conversación",
        "",
        "Si esta skill te sirvió para bajar un agente a producción, hablemos. "
        "Acompaño a equipos B2B a diseñar agentes con Agno, contratos claros y control humano.",
        "",
    ]
    if manifest.author_name:
        lines.append(f"**{manifest.author_name}**")
        lines.append("")
    if manifest.github_url:
        lines.append(f"- GitHub: {manifest.github_url}")
    if manifest.linkedin_url:
        lines.append(f"- LinkedIn: {manifest.linkedin_url}")
    lines.append("")
    return "\n".join(lines)


def _populate(archive: zipfile.ZipFile, validated: ValidatedSkill) -> None:
    compiled = compile_skill_markdown(
        validated.skill_markdown,
        render_footer(validated),
    )
    archive.writestr("SKILL.md", compiled.encode("utf-8"))
    written = {"SKILL.md"}

    skill_dir = validated.skill_dir
    for current, dirnames, filenames in os.walk(skill_dir, followlinks=False):
        dirnames[:] = [name for name in dirnames if name not in {".git", "__pycache__"}]
        current_path = Path(current)
        for filename in filenames:
            path = current_path / filename
            relative = path.relative_to(skill_dir).as_posix()
            if relative in EXCLUDED_FROM_ZIP or _is_packaged_env(filename):
                continue
            _reject_unsafe_zip_name(relative)
            archive.write(path, relative)
            written.add(relative)

    for shared in validated.shared_files:
        target = f"references/{shared.name}"
        if target in written:
            raise ReferenceCollisionError(
                f"{target} ya existe en la skill y también está declarada en shared_references."
            )
        _reject_unsafe_zip_name(target)
        archive.write(shared, target)
        written.add(target)


def _effective_limit(max_bytes: int) -> int:
    if max_bytes <= 0:
        raise ValueError("max_bytes debe ser positivo")
    return min(max_bytes, SAFETY_LIMIT_BYTES)


def _reject_unsafe_zip_name(name: str) -> None:
    parts = Path(name).parts
    if name.startswith("/") or ".." in parts or not name:
        raise ValueError(f"Ruta insegura para el zip: {name}")


def _is_packaged_env(filename: str) -> bool:
    return filename == ".env" or filename.startswith(".env.")
