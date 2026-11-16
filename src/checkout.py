"""Cobro único de una skill con Stripe Checkout hospedado.

El cliente paga en la página de Stripe. La entrega se confirma en el webhook,
cuando `payment_status` deja de ser `unpaid`. La página de éxito no entrega nada.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import stripe
from stripe import StripeClient

from src.validator import ValidatedSkill

API_VERSION = "2026-10-28.endive"
# Sufijo de 8 letras, fijo, para agrupar este flujo en Checkout Studio.
INTEGRATION_IDENTIFIER = "agensi_hosted_web_kpmqzwvx"
CURRENCY = "usd"
MINIMUM_CENTS = 50
FULFILLMENT_EVENTS = frozenset(
    {
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
    }
)


class CheckoutError(Exception):
    """El cobro no se puede armar o la firma del webhook no cierra."""


def _meta(session: Any, key: str) -> str | None:
    metadata = getattr(session, "metadata", None) or {}
    if isinstance(metadata, dict):
        value = metadata.get(key)
    else:
        value = metadata.get(key) if hasattr(metadata, "get") else None
    if value is None:
        return None
    return str(value)


@dataclass(frozen=True)
class CheckoutLink:
    session_id: str
    url: str
    price_id: str
    amount_cents: int
    currency: str
    skill: str
    version: str


@dataclass(frozen=True)
class FulfillmentResult:
    session_id: str
    status: str
    skill: str | None = None
    version: str | None = None


class FulfillmentLedger:
    """Registro local de sesiones ya entregadas. Aguanta reintentos del webhook."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def get(self, session_id: str) -> dict[str, Any] | None:
        return self._read().get(session_id)

    def mark(self, session_id: str, record: dict[str, Any]) -> None:
        data = self._read()
        data[session_id] = record
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(self.path)

    def _read(self) -> dict[str, Any]:
        if not self.path.is_file():
            return {}
        loaded = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise CheckoutError(f"El registro {self.path} no es un objeto JSON.")
        return loaded


def stripe_client_from_env() -> StripeClient:
    """Arma el cliente con la clave restringida del entorno. No usa la clave global."""
    api_key = os.environ.get("STRIPE_API_KEY", "").strip()
    if not api_key:
        raise CheckoutError(
            "Falta STRIPE_API_KEY. Usá una clave restringida (rk_) del sandbox, no la pegues en el código."
        )
    return StripeClient(api_key, stripe_version=API_VERSION)


def amount_cents(price: float) -> int:
    cents = int((Decimal(str(price)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if cents < MINIMUM_CENTS:
        raise CheckoutError(
            f"El precio sugerido tiene que ser al menos {MINIMUM_CENTS / 100:.2f} USD para cobrar con Stripe."
        )
    return cents


def lookup_key(skill: ValidatedSkill) -> str:
    return f"{skill.frontmatter.name}-{skill.manifest.version}"


def ensure_price(client: Any, skill: ValidatedSkill) -> tuple[str, int]:
    """Reutiliza el Price de esa versión o lo crea si el monto cambió."""
    cents = amount_cents(skill.manifest.suggested_price)
    key = lookup_key(skill)
    existing = client.v1.prices.list(params={"lookup_keys": [key], "active": True, "limit": 1})
    for price in getattr(existing, "data", []) or []:
        if getattr(price, "unit_amount", None) == cents and getattr(price, "currency", None) == CURRENCY:
            return price.id, cents

    product = client.v1.products.create(
        params={
            "name": skill.frontmatter.name,
            "description": skill.frontmatter.description,
            "metadata": {
                "skill": skill.frontmatter.name,
                "version": skill.manifest.version,
            },
        }
    )
    created = client.v1.prices.create(
        params={
            "product": product.id,
            "unit_amount": cents,
            "currency": CURRENCY,
            "lookup_key": key,
            "transfer_lookup_key": True,
        }
    )
    return created.id, cents


def create_checkout(client: Any, skill: ValidatedSkill, success_url: str, cancel_url: str) -> CheckoutLink:
    """Crea una Checkout Session hospedada. No fija payment_method_types."""
    if "{CHECKOUT_SESSION_ID}" not in success_url:
        raise CheckoutError("success_url tiene que incluir {CHECKOUT_SESSION_ID}.")
    price_id, cents = ensure_price(client, skill)
    session = client.v1.checkout.sessions.create(
        params={
            "mode": "payment",
            "line_items": [{"price": price_id, "quantity": 1}],
            "success_url": success_url,
            "cancel_url": cancel_url,
            "adaptive_pricing": {"enabled": True},
            "integration_identifier": INTEGRATION_IDENTIFIER,
            "client_reference_id": lookup_key(skill)[:200],
            "metadata": {
                "skill": skill.frontmatter.name,
                "version": skill.manifest.version,
            },
        }
    )
    url = getattr(session, "url", None)
    if not url:
        raise CheckoutError("Stripe no devolvió la URL de Checkout.")
    return CheckoutLink(
        session_id=session.id,
        url=url,
        price_id=price_id,
        amount_cents=cents,
        currency=CURRENCY,
        skill=skill.frontmatter.name,
        version=skill.manifest.version,
    )


def fulfill_checkout(client: Any, session_id: str, ledger: FulfillmentLedger) -> FulfillmentResult:
    """Entrega una sola vez, y solo si el pago ya no está unpaid."""
    previous = ledger.get(session_id)
    if previous is not None:
        return FulfillmentResult(
            session_id=session_id,
            status="already_fulfilled",
            skill=previous.get("skill"),
            version=previous.get("version"),
        )

    session = client.v1.checkout.sessions.retrieve(session_id, params={"expand": ["line_items"]})
    payment_status = getattr(session, "payment_status", "unpaid")
    skill = _meta(session, "skill")
    version = _meta(session, "version")

    if payment_status == "unpaid":
        return FulfillmentResult(session_id=session_id, status="pending", skill=skill, version=version)

    ledger.mark(
        session_id,
        {
            "skill": skill,
            "version": version,
            "payment_status": payment_status,
        },
    )
    return FulfillmentResult(session_id=session_id, status="fulfilled", skill=skill, version=version)


def parse_event(payload: bytes, signature: str, secret: str) -> Any:
    if not secret:
        raise CheckoutError("Falta STRIPE_WEBHOOK_SECRET.")
    try:
        return stripe.Webhook.construct_event(payload, signature, secret)
    except (ValueError, stripe.SignatureVerificationError) as exc:
        raise CheckoutError("No se pudo verificar el webhook de Stripe.") from exc


def handle_webhook(
    client: Any,
    payload: bytes,
    signature: str,
    secret: str,
    ledger: FulfillmentLedger,
) -> FulfillmentResult | None:
    """Procesa el evento. Devuelve None si no es un evento de entrega."""
    event = parse_event(payload, signature, secret)
    event_type = event["type"] if isinstance(event, dict) else event.type
    if event_type not in FULFILLMENT_EVENTS:
        return None
    data = event["data"] if isinstance(event, dict) else event.data
    obj = data["object"] if isinstance(data, dict) else data.object
    session_id = obj["id"] if isinstance(obj, dict) else obj.id
    return fulfill_checkout(client, session_id, ledger)
