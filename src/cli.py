"""Interfaz de línea de comandos: new, validate y build."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import typer
import yaml
from pydantic import ValidationError

from src.builder import PackageTooLargeError, ReferenceCollisionError, build_skill
from src.checkout import CheckoutError, create_checkout, stripe_client_from_env
from src.pay_server import serve
from src.schemas import SkillFrontmatter, SkillManifest
from src.validator import SecretLeakError, validate_named

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Creá, validá y empaquetá Skills para el marketplace Agensi.io.",
)


def resolve_root(explicit: Path | None) -> Path:
    """Ubica el monorepo a partir de `--root` o del directorio actual."""
    if explicit is not None:
        root = explicit.expanduser().resolve()
    else:
        cwd = Path.cwd().resolve()
        if (cwd / "catalog").is_dir() and (cwd / "shared_references").is_dir():
            root = cwd
        else:
            root = cwd
            for candidate in [cwd, *cwd.parents]:
                if (candidate / "pyproject.toml").is_file() and (candidate / "catalog").is_dir():
                    root = candidate
                    break
    if not (root / "catalog").is_dir() or not (root / "shared_references").is_dir():
        raise FileNotFoundError(
            f"La raíz {root} no tiene catalog/ y shared_references/. Pasá --root si hace falta."
        )
    return root


@contextmanager
def _cli_errors() -> Iterator[None]:
    try:
        yield
    except typer.Exit:
        raise
    except (
        ValidationError,
        SecretLeakError,
        PackageTooLargeError,
        ReferenceCollisionError,
        CheckoutError,
        ValueError,
        FileNotFoundError,
        FileExistsError,
        json.JSONDecodeError,
        yaml.YAMLError,
    ) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc


@app.command("new")
def new_cmd(
    name: str = typer.Argument(..., help="Nombre kebab-case de la skill."),
    description: str = typer.Option(..., "--description", "-d", help="Texto de conversión, 20 a 300 caracteres."),
    version: str = typer.Option("0.1.0", "--version", help="Versión semver inicial."),
    price: float = typer.Option(0, "--price", help="Precio sugerido del marketplace."),
    tags: str = typer.Option("", "--tags", help="Tags separados por coma."),
    author: str | None = typer.Option(None, "--author", help="Nombre que va en el pie de firma."),
    github: str | None = typer.Option(None, "--github", help="URL de GitHub para el pie de firma."),
    linkedin: str | None = typer.Option(None, "--linkedin", help="URL de LinkedIn para el pie de firma."),
    root: Path | None = typer.Option(None, "--root", help="Raíz del monorepo."),
) -> None:
    """Crea catalog/<nombre> con manifest, SKILL.md, scripts/ y references/."""
    with _cli_errors():
        project = resolve_root(root)
        frontmatter = SkillFrontmatter(name=name, description=description)
        manifest = SkillManifest(
            name=frontmatter.name,
            version=version,
            suggested_price=price,
            shared_references=[],
            tags=[piece.strip() for piece in tags.split(",") if piece.strip()],
            author_name=author,
            github_url=github,
            linkedin_url=linkedin,
        )
        skill_dir = project / "catalog" / frontmatter.name
        if skill_dir.exists():
            raise FileExistsError(f"Ya existe {skill_dir}")

        (skill_dir / "scripts").mkdir(parents=True)
        (skill_dir / "references").mkdir()
        (skill_dir / "scripts" / ".gitkeep").write_text("", encoding="utf-8")
        (skill_dir / "references" / ".gitkeep").write_text("", encoding="utf-8")
        dumped = yaml.safe_dump(
            frontmatter.model_dump(),
            sort_keys=False,
            allow_unicode=True,
            width=1000,
        ).strip()
        skill_md = (
            f"---\n{dumped}\n---\n\n"
            f"# {frontmatter.name}\n\n"
            "Describí el procedimiento que el agente tiene que seguir.\n\n"
            "## Referencias\n\n"
            "Declará en `manifest.json` los archivos de `shared_references/` "
            "que quieras inyectar en `references/`.\n"
        )
        (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
        (skill_dir / "manifest.json").write_text(
            json.dumps(
                manifest.model_dump(mode="json", by_alias=True, exclude_none=True),
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        typer.echo(f"Skill creada en {skill_dir.relative_to(project)}")


@app.command("validate")
def validate_cmd(
    skill_name: str = typer.Argument(..., help="Nombre de la skill dentro de catalog/."),
    root: Path | None = typer.Option(None, "--root", help="Raíz del monorepo."),
) -> None:
    """Valida frontmatter, manifest, referencias y secretos. No genera el zip."""
    with _cli_errors():
        project = resolve_root(root)
        checked = validate_named(skill_name, project)
        references = ", ".join(checked.manifest.shared_references) or "ninguna"
        tag_list = ", ".join(checked.manifest.tags) or "ninguno"
        typer.echo(
            f"{checked.frontmatter.name} v{checked.manifest.version} OK\n"
            f"precio sugerido: {_format_price(checked.manifest.suggested_price)}\n"
            f"referencias: {references}\n"
            f"tags: {tag_list}"
        )


@app.command("build")
def build_cmd(
    skill_name: str = typer.Argument(..., help="Nombre de la skill dentro de catalog/."),
    root: Path | None = typer.Option(None, "--root", help="Raíz del monorepo."),
) -> None:
    """Valida la skill y escribe dist/<nombre>-v<version>.zip."""
    with _cli_errors():
        project = resolve_root(root)
        archive = build_skill(skill_name, root=project)
        size = archive.stat().st_size
        try:
            shown = archive.relative_to(project)
        except ValueError:
            shown = archive
        typer.echo(f"Paquete listo: {shown} ({_format_bytes(size)})")


checkout_app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Cobrá una skill con Stripe Checkout hospedado (pago único).",
)
app.add_typer(checkout_app, name="checkout")


@checkout_app.command("session")
def checkout_session_cmd(
    skill_name: str = typer.Argument(..., help="Nombre de la skill dentro de catalog/."),
    success_url: str = typer.Option(
        "http://127.0.0.1:4242/success?session_id={CHECKOUT_SESSION_ID}",
        "--success-url",
        help="URL de vuelta. Tiene que incluir {CHECKOUT_SESSION_ID}.",
    ),
    cancel_url: str = typer.Option(
        "http://127.0.0.1:4242/cancel",
        "--cancel-url",
        help="URL si la persona cancela.",
    ),
    root: Path | None = typer.Option(None, "--root", help="Raíz del monorepo."),
) -> None:
    """Crea una Checkout Session y muestra la URL de pago. No entrega el producto."""
    with _cli_errors():
        project = resolve_root(root)
        skill = validate_named(skill_name, project)
        link = create_checkout(stripe_client_from_env(), skill, success_url, cancel_url)
        typer.echo(
            f"{link.skill} v{link.version}\n"
            f"sesión: {link.session_id}\n"
            f"precio: {link.amount_cents} {link.currency}\n"
            f"url: {link.url}"
        )


@checkout_app.command("serve")
def checkout_serve_cmd(
    host: str = typer.Option("127.0.0.1", "--host", help="Host del servidor local."),
    port: int = typer.Option(4242, "--port", help="Puerto del servidor local."),
    root: Path | None = typer.Option(None, "--root", help="Raíz del monorepo."),
) -> None:
    """Sirve el botón de pago, las páginas de vuelta y POST /webhook."""
    with _cli_errors():
        project = resolve_root(root)
        secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
        if not secret:
            raise CheckoutError(
                "Falta STRIPE_WEBHOOK_SECRET. En otra terminal: "
                "stripe listen --forward-to localhost:4242/webhook"
            )
        client = stripe_client_from_env()
        typer.echo(f"Checkout en http://{host}:{port}/  webhook en /webhook")
        serve(project, client, host, port, secret)


def _format_price(value: float) -> str:
    if value.is_integer():
        return str(int(value))
    return str(value)


def _format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"
