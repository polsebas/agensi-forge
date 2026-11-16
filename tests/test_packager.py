"""Escenarios BDD de spec_agensi_packager y contratos Pydantic asociados."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from typer.testing import CliRunner

from src.builder import (
    FOOTER_MARKER,
    HARD_LIMIT_BYTES,
    SAFETY_LIMIT_BYTES,
    PackageTooLargeError,
    build_skill,
)
from src.cli import app
from src.schemas import SkillFrontmatter, SkillManifest
from src.validator import SecretLeakError

VALID_DESCRIPTION = (
    "Diseñá agentes enterprise con Agno y el Sistema de Documentación Dual: "
    "bucle PRAO, HitL y stack async."
)
GITHUB = "https://github.com/agensi/forge"
LINKEDIN = "https://www.linkedin.com/in/agensi"
RUNNER = CliRunner()


def _salida(result: object) -> str:
    stdout = getattr(result, "stdout", "") or ""
    stderr = getattr(result, "stderr", "") or ""
    output = getattr(result, "output", "") or ""
    return f"{stdout}{stderr}{output}"


def write_project(
    root: Path,
    *,
    skill_name: str = "enterprise-agno-architect",
    include_description: bool = True,
    description: str = VALID_DESCRIPTION,
    token_source: str | None = None,
    env_line: str | None = None,
) -> Path:
    """Arma un monorepo mínimo para ejercitar validate y build."""
    shared = root / "shared_references"
    shared.mkdir(parents=True)
    (shared / "cognitive_architecture.md").write_text(
        "# Qué\n\nBucle PRAO y control humano.\n",
        encoding="utf-8",
    )
    (shared / "agno_environment.md").write_text(
        "# Cómo\n\nFastAPI async, Pydantic y temperatura 0.0.\n",
        encoding="utf-8",
    )
    (shared / "bdd_spec_template.md").write_text("# Plantilla\n", encoding="utf-8")

    skill = root / "catalog" / skill_name
    (skill / "scripts").mkdir(parents=True)
    (skill / "references").mkdir()
    (skill / "references" / "local.md").write_text("referencia propia\n", encoding="utf-8")
    (skill / "scripts" / "ping.py").write_text("print('ok')\n", encoding="utf-8")

    frontmatter: dict[str, str] = {"name": skill_name}
    if include_description:
        frontmatter["description"] = description
    dumped = yaml.safe_dump(
        frontmatter,
        sort_keys=False,
        allow_unicode=True,
        width=1000,
    ).strip()
    (skill / "SKILL.md").write_text(
        f"---\n{dumped}\n---\n\n# Skill\n\nProcedimiento de la skill.\n",
        encoding="utf-8",
    )
    manifest = {
        "version": "1.0.0",
        "suggested_price": 149,
        "shared_references": ["cognitive_architecture.md", "agno_environment.md"],
        "tags": ["agno", "enterprise"],
        "author_name": "Agensi",
        "github_url": GITHUB,
        "linkedin_url": LINKEDIN,
    }
    (skill / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )
    if token_source is not None:
        (skill / "scripts" / "leak.py").write_text(token_source, encoding="utf-8")
    if env_line is not None:
        (skill / "scripts" / ".env").write_text(env_line, encoding="utf-8")
    return root


def test_frontmatter_rechaza_name_que_no_es_kebab() -> None:
    with pytest.raises(ValidationError):
        SkillFrontmatter(name="Enterprise Agno", description=VALID_DESCRIPTION)


def test_frontmatter_rechaza_description_vacia() -> None:
    with pytest.raises(ValidationError) as caught:
        SkillFrontmatter(name="enterprise-agno-architect", description="   ")
    assert "description" in str(caught.value)


def test_manifest_rechaza_rutas_en_referencias_compartidas() -> None:
    with pytest.raises(ValidationError):
        SkillManifest(
            version="1.0.0",
            suggested_price=0,
            shared_references=["../secreto.md"],
            tags=[],
        )


def test_limites_de_tamano_respetan_el_margen_de_48_mb() -> None:
    assert SAFETY_LIMIT_BYTES == 48 * 1024 * 1024
    assert HARD_LIMIT_BYTES == 50 * 1024 * 1024
    assert SAFETY_LIMIT_BYTES < HARD_LIMIT_BYTES


def test_escenario_1_empaquetado_exitoso_inyecta_referencias_y_footer(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = write_project(tmp_path)
    source = (project / "catalog" / "enterprise-agno-architect" / "SKILL.md").read_text(encoding="utf-8")
    monkeypatch.chdir(project)

    result = RUNNER.invoke(app, ["build", "enterprise-agno-architect"])

    assert result.exit_code == 0, _salida(result)
    archive = project / "dist" / "enterprise-agno-architect-v1.0.0.zip"
    assert archive.is_file()
    assert archive.stat().st_size < HARD_LIMIT_BYTES
    assert archive.stat().st_size <= SAFETY_LIMIT_BYTES
    assert FOOTER_MARKER not in source
    assert FOOTER_MARKER not in (project / "catalog" / "enterprise-agno-architect" / "SKILL.md").read_text(
        encoding="utf-8"
    )

    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        assert "SKILL.md" in names
        assert not any(name.endswith("/SKILL.md") for name in names)
        compiled = bundle.read("SKILL.md").decode("utf-8")
        assert FOOTER_MARKER in compiled
        assert GITHUB in compiled
        assert LINKEDIN in compiled
        assert bundle.read("references/cognitive_architecture.md") == (
            project / "shared_references" / "cognitive_architecture.md"
        ).read_bytes()
        assert bundle.read("references/agno_environment.md") == (
            project / "shared_references" / "agno_environment.md"
        ).read_bytes()
        assert bundle.read("references/local.md") == b"referencia propia\n"
        assert "scripts/ping.py" in names
        assert "references/bdd_spec_template.md" not in names
        assert "manifest.json" not in names


def test_escenario_2_frontmatter_sin_description_aborta_sin_zip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = write_project(tmp_path, include_description=False)
    monkeypatch.chdir(project)

    with pytest.raises(ValidationError) as caught:
        build_skill("enterprise-agno-architect", root=project)
    assert any(tuple(error["loc"]) == ("description",) for error in caught.value.errors())

    validate_result = RUNNER.invoke(app, ["validate", "enterprise-agno-architect"])
    build_result = RUNNER.invoke(app, ["build", "enterprise-agno-architect"])

    assert validate_result.exit_code != 0
    assert build_result.exit_code != 0
    assert "description" in _salida(validate_result)
    assert "description" in _salida(build_result)
    assert not any((project / "dist").glob("*.zip"))


@pytest.mark.parametrize(
    ("token_source", "env_line", "line_number", "fragmento"),
    [
        (
            '# helper\ntoken = "sk-supersecretkey1234567890"\n',
            None,
            2,
            "sk-supersecretkey1234567890",
        ),
        (None, "API_TOKEN=abc123\n", 1, "API_TOKEN=abc123"),
    ],
)
def test_escenario_3_secretos_o_env_abortan_antes_del_zip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    token_source: str | None,
    env_line: str | None,
    line_number: int,
    fragmento: str,
) -> None:
    project = write_project(tmp_path, token_source=token_source, env_line=env_line)
    monkeypatch.chdir(project)

    with pytest.raises(SecretLeakError) as caught:
        build_skill("enterprise-agno-architect", root=project)

    assert caught.value.line_number == line_number
    assert fragmento in caught.value.line
    assert fragmento in str(caught.value)

    result = RUNNER.invoke(app, ["build", "enterprise-agno-architect"])
    assert result.exit_code != 0
    assert fragmento in _salida(result)
    assert f":{line_number}:" in _salida(result)
    assert not any((project / "dist").glob("*.zip"))
    assert not any((project / "dist").glob("*.partial"))


def test_builder_borra_el_parcial_si_el_zip_supera_el_margen(tmp_path: Path) -> None:
    project = write_project(tmp_path)
    with pytest.raises(PackageTooLargeError):
        build_skill("enterprise-agno-architect", root=project, max_bytes=1)
    dist = project / "dist"
    assert not any(dist.glob("*.zip"))
    assert not any(dist.glob("*.partial"))


def test_new_crea_una_skill_que_valida(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "shared_references").mkdir()
    (tmp_path / "catalog").mkdir()
    monkeypatch.chdir(tmp_path)

    created = RUNNER.invoke(
        app,
        [
            "new",
            "b2b-apollo-prospector",
            "--description",
            VALID_DESCRIPTION,
            "--price",
            "99",
            "--tags",
            "apollo,b2b",
        ],
    )
    assert created.exit_code == 0, _salida(created)
    skill = tmp_path / "catalog" / "b2b-apollo-prospector"
    assert (skill / "SKILL.md").is_file()
    assert (skill / "manifest.json").is_file()
    assert (skill / "scripts").is_dir()
    assert (skill / "references").is_dir()

    checked = RUNNER.invoke(app, ["validate", "b2b-apollo-prospector"])
    assert checked.exit_code == 0, _salida(checked)


def test_semilla_real_enterprise_agno_architect(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    source = (root / "catalog" / "enterprise-agno-architect" / "SKILL.md").read_text(encoding="utf-8")
    assert FOOTER_MARKER not in source

    archive = build_skill(
        "enterprise-agno-architect",
        root=root,
        dist_dir=tmp_path / "dist",
    )

    assert archive.name == "enterprise-agno-architect-v1.0.0.zip"
    assert archive.stat().st_size < HARD_LIMIT_BYTES
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        assert "SKILL.md" in names
        assert not any(name.endswith("/SKILL.md") for name in names)
        compiled = bundle.read("SKILL.md").decode("utf-8")
        assert FOOTER_MARKER in compiled
        assert "https://github.com/polsebas/Agentes_IA" in compiled
        assert "https://linkedin.com/in/pablomereles" in compiled
        cognitive = bundle.read("references/cognitive_architecture.md").decode("utf-8")
        agno = bundle.read("references/agno_environment.md").decode("utf-8")
        assert "Bucle PRAO" in cognitive
        assert "Temperatura 0.0" in agno
        assert "references/enterprise_delivery.md" in names
        assert "scripts/checklist.py" in names
        assert "references/bdd_spec_template.md" not in names
        assert "manifest.json" not in names
