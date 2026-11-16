"""Servidor local de Checkout: botón, páginas de vuelta y webhook."""

from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from pydantic import ValidationError

from src.checkout import (
    CheckoutError,
    FulfillmentLedger,
    create_checkout,
    handle_webhook,
)
from src.validator import SecretLeakError, validate_named


def _page(title: str, body: str) -> bytes:
    html = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>{title}</title>
</head>
<body>
  <main>
    <h1>{title}</h1>
    {body}
  </main>
</body>
</html>
"""
    return html.encode("utf-8")


def list_skills(root: Path) -> list[str]:
    catalog = root / "catalog"
    if not catalog.is_dir():
        return []
    names = [
        path.name
        for path in sorted(catalog.iterdir())
        if path.is_dir() and (path / "manifest.json").is_file() and (path / "SKILL.md").is_file()
    ]
    return names


def make_handler(root: Path, client: object, ledger: FulfillmentLedger, public_base: str, webhook_secret: str):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path in {"/", "/checkout"}:
                options = "\n".join(
                    f'<option value="{html.escape(name)}">{html.escape(name)}</option>'
                    for name in list_skills(root)
                )
                if not options:
                    options = '<option value="">No hay skills en catalog/</option>'
                body = (
                    "<p>Pago único con Checkout hospedado. Stripe elige los medios de pago.</p>"
                    '<form action="/create-checkout-session" method="post">'
                    f'<label>Skill <select name="skill">{options}</select></label> '
                    '<button type="submit">Pagar</button>'
                    "</form>"
                )
                self._html(200, _page("Cobrar una skill", body))
                return
            if path == "/success":
                self._html(
                    200,
                    _page(
                        "Gracias",
                        "<p>Si el pago se acreditó, el webhook lo registra. Esta página no entrega el producto.</p>",
                    ),
                )
                return
            if path == "/cancel":
                self._html(200, _page("Pago cancelado", "<p>No se cobró nada.</p>"))
                return
            self._html(404, _page("No está", "<p>Esa ruta no existe.</p>"))

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length)
            if path == "/create-checkout-session":
                self._create_session(raw)
                return
            if path == "/webhook":
                self._webhook(raw)
                return
            self._html(404, _page("No está", "<p>Esa ruta no existe.</p>"))

        def _create_session(self, raw: bytes) -> None:
            form = parse_qs(raw.decode("utf-8"), keep_blank_values=False)
            skill_name = (form.get("skill") or [""])[0].strip()
            try:
                skill = validate_named(skill_name, root)
                link = create_checkout(
                    client,
                    skill,
                    success_url=f"{public_base}/success?session_id={{CHECKOUT_SESSION_ID}}",
                    cancel_url=f"{public_base}/cancel",
                )
            except (CheckoutError, ValidationError, SecretLeakError, ValueError, FileNotFoundError) as exc:
                self._html(400, _page("No se pudo cobrar", f"<p>{html.escape(str(exc))}</p>"))
                return
            self.send_response(303)
            self.send_header("Location", link.url)
            self.end_headers()

        def _webhook(self, raw: bytes) -> None:
            signature = self.headers.get("Stripe-Signature", "")
            try:
                result = handle_webhook(client, raw, signature, webhook_secret, ledger)
            except CheckoutError:
                self._bytes(400, b'{"error":"invalid signature"}', "application/json")
                return
            except Exception:
                self._bytes(500, b'{"error":"fulfillment failed"}', "application/json")
                return
            body = json.dumps(
                {"received": True, "status": None if result is None else result.status}
            ).encode("utf-8")
            self._bytes(200, body, "application/json")

        def _html(self, status: int, payload: bytes) -> None:
            self._bytes(status, payload, "text/html; charset=utf-8")

        def _bytes(self, status: int, payload: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, fmt: str, *args: object) -> None:
            return

    return Handler


def serve(root: Path, client: object, host: str, port: int, webhook_secret: str) -> None:
    ledger = FulfillmentLedger(root / "var" / "fulfilled-sessions.json")
    public_base = f"http://{host}:{port}" if host != "0.0.0.0" else f"http://127.0.0.1:{port}"
    handler = make_handler(root, client, ledger, public_base, webhook_secret)
    server = ThreadingHTTPServer((host, port), handler)
    try:
        server.serve_forever()
    finally:
        server.server_close()
