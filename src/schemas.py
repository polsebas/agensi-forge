"""Modelos Pydantic v2 del frontmatter y del manifest de compilación."""

from __future__ import annotations

import re
from typing import Any

import yaml
from pydantic import AliasChoices, AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator

KEBAB_CASE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
REFERENCE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
FRONTMATTER_BLOCK = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.DOTALL)

DESCRIPTION_MIN = 20
DESCRIPTION_MAX = 300


class SkillFrontmatter(BaseModel):
    """Contrato del bloque YAML que abre SKILL.md.

    `name` y `description` son obligatorios. Cualquier otro campo se ignora
    para no romper skills que sumen metadatos opcionales del marketplace.
    """

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    name: str = Field(min_length=1)
    description: str

    @field_validator("name")
    @classmethod
    def name_must_be_kebab_case(cls, value: str) -> str:
        if not KEBAB_CASE.fullmatch(value):
            raise ValueError("name debe estar en kebab-case (minúsculas, números y guiones)")
        return value

    @field_validator("description", mode="before")
    @classmethod
    def description_must_be_useful(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        text = value.strip()
        if not text:
            raise ValueError("description no puede estar vacío")
        if len(text) < DESCRIPTION_MIN or len(text) > DESCRIPTION_MAX:
            raise ValueError(
                f"description debe tener entre {DESCRIPTION_MIN} y {DESCRIPTION_MAX} caracteres"
            )
        return text


class SkillManifest(BaseModel):
    """Configuración de compilación de una skill del catálogo.

    Los enlaces del autor alimentan el pie de firma que el builder inyecta
    en el SKILL.md compilado. Son opcionales: sin URL el zip igual se arma.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=True)

    name: str | None = None
    version: str
    suggested_price: float = Field(
        ge=0,
        validation_alias=AliasChoices("price", "suggested_price"),
        serialization_alias="price",
    )
    shared_references: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    author_name: str | None = None
    github_url: AnyHttpUrl | None = None
    linkedin_url: AnyHttpUrl | None = None

    @field_validator("name")
    @classmethod
    def manifest_name_must_be_kebab_case(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not KEBAB_CASE.fullmatch(value):
            raise ValueError("name debe estar en kebab-case (minúsculas, números y guiones)")
        return value

    @field_validator("version")
    @classmethod
    def version_must_be_semver(cls, value: str) -> str:
        if not SEMVER.fullmatch(value):
            raise ValueError("version debe ser semver (por ejemplo 1.0.0)")
        return value

    @field_validator("shared_references")
    @classmethod
    def references_must_be_filenames(cls, value: list[str]) -> list[str]:
        for item in value:
            if not REFERENCE_NAME.fullmatch(item):
                raise ValueError(
                    f"referencia compartida inválida: {item!r}. Usá solo el nombre de archivo, sin rutas."
                )
        return value

    @field_validator("tags")
    @classmethod
    def tags_must_be_kebab_case(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in value:
            tag = item.strip()
            if not KEBAB_CASE.fullmatch(tag):
                raise ValueError(f"tag inválido: {tag!r}. Usá kebab-case.")
            cleaned.append(tag)
        return cleaned

    @field_validator("author_name")
    @classmethod
    def blank_author_is_missing(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None

    @field_validator("github_url", "linkedin_url", mode="before")
    @classmethod
    def blank_url_is_missing(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


def split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Separa el bloque YAML inicial del cuerpo de SKILL.md."""
    match = FRONTMATTER_BLOCK.match(text)
    if not match:
        raise ValueError("SKILL.md debe iniciar con un bloque YAML delimitado por ---")
    loaded = yaml.safe_load(match.group(1))
    if loaded is None:
        loaded = {}
    if not isinstance(loaded, dict):
        raise ValueError("El frontmatter YAML debe ser un mapeo de campos")
    return loaded, text[match.end() :]


def parse_frontmatter(text: str) -> SkillFrontmatter:
    """Valida el frontmatter. Si falta un campo, propaga ValidationError."""
    data, _body = split_frontmatter(text)
    return SkillFrontmatter.model_validate(data)
