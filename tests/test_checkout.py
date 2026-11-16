"""Checkout hospedado: parámetros, entrega idempotente y firma del webhook."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.checkout import (
    INTEGRATION_IDENTIFIER,
    CheckoutError,
    FulfillmentLedger,
    amount_cents,
    create_checkout,
    fulfill_checkout,
    handle_webhook,
)
from src.schemas import SkillFrontmatter, SkillManifest
from src.validator import ValidatedSkill


def _skill(price: float = 99) -> ValidatedSkill:
    frontmatter = SkillFrontmatter(
        name="enterprise-agno-architect",
        description="Diseñá agentes enterprise con Agno y el Sistema de Documentación Dual.",
    )
    manifest = SkillManifest(name=frontmatter.name, version="1.0.0", suggested_price=price)
    return ValidatedSkill(
        skill_dir=Path("catalog/enterprise-agno-architect"),
        frontmatter=frontmatter,
        manifest=manifest,
        skill_markdown="",
        shared_files=(),
    )


class _Prices:
    def __init__(self) -> None:
        self.created: list[dict] = []

    def list(self, params: dict) -> SimpleNamespace:
        return SimpleNamespace(data=[])

    def create(self, params: dict) -> SimpleNamespace:
        self.created.append(params)
        return SimpleNamespace(id="price_test_123", unit_amount=params["unit_amount"], currency="usd")


class _Products:
    def __init__(self) -> None:
        self.created: list[dict] = []

    def create(self, params: dict) -> SimpleNamespace:
        self.created.append(params)
        return SimpleNamespace(id="prod_test_123")


class _Sessions:
    def __init__(self, payment_status: str = "paid") -> None:
        self.created: list[dict] = []
        self.payment_status = payment_status

    def create(self, params: dict) -> SimpleNamespace:
        self.created.append(params)
        return SimpleNamespace(id="cs_test_123", url="https://checkout.stripe.com/c/pay/cs_test_123")

    def retrieve(self, session_id: str, params: dict) -> SimpleNamespace:
        return SimpleNamespace(
            id=session_id,
            payment_status=self.payment_status,
            metadata={"skill": "enterprise-agno-architect", "version": "1.0.0"},
            line_items=SimpleNamespace(data=[]),
        )


class _Client:
    def __init__(self, payment_status: str = "paid") -> None:
        self.v1 = SimpleNamespace(
            prices=_Prices(),
            products=_Products(),
            checkout=SimpleNamespace(sessions=_Sessions(payment_status)),
        )


def _sign(payload: bytes, secret: str) -> str:
    timestamp = int(time.time())
    signed = f"{timestamp}.".encode() + payload
    digest = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def test_session_uses_hosted_checkout_without_payment_method_types() -> None:
    client = _Client()
    link = create_checkout(
        client,
        _skill(),
        success_url="http://127.0.0.1:4242/success?session_id={CHECKOUT_SESSION_ID}",
        cancel_url="http://127.0.0.1:4242/cancel",
    )
    params = client.v1.checkout.sessions.created[0]
    assert link.url.startswith("https://checkout.stripe.com/")
    assert params["mode"] == "payment"
    assert params["adaptive_pricing"] == {"enabled": True}
    assert params["integration_identifier"] == INTEGRATION_IDENTIFIER
    assert "payment_method_types" not in params
    assert params["line_items"] == [{"price": "price_test_123", "quantity": 1}]
    assert client.v1.prices.created[0]["currency"] == "usd"
    assert client.v1.prices.created[0]["unit_amount"] == 9900


def test_rejects_price_below_stripe_minimum() -> None:
    with pytest.raises(CheckoutError):
        amount_cents(0.49)


def test_fulfillment_is_idempotent_and_skips_unpaid(tmp_path: Path) -> None:
    ledger = FulfillmentLedger(tmp_path / "fulfilled.json")
    pending = fulfill_checkout(_Client("unpaid"), "cs_test_wait", ledger)
    assert pending.status == "pending"
    assert ledger.get("cs_test_wait") is None

    first = fulfill_checkout(_Client("paid"), "cs_test_123", ledger)
    second = fulfill_checkout(_Client("paid"), "cs_test_123", ledger)
    assert first.status == "fulfilled"
    assert second.status == "already_fulfilled"


def test_webhook_fulfills_only_signed_completion_events(tmp_path: Path) -> None:
    secret = "whsec_test_secret"
    ledger = FulfillmentLedger(tmp_path / "fulfilled.json")
    payload = json.dumps(
        {
            "id": "evt_test",
            "object": "event",
            "type": "checkout.session.completed",
            "data": {"object": {"id": "cs_test_123", "object": "checkout.session"}},
        }
    ).encode()
    client = _Client("paid")

    with pytest.raises(CheckoutError):
        handle_webhook(client, payload, "t=1,v1=nope", secret, ledger)

    result = handle_webhook(client, payload, _sign(payload, secret), secret, ledger)
    assert result is not None
    assert result.status == "fulfilled"

    ignored = json.dumps(
        {
            "id": "evt_other",
            "object": "event",
            "type": "payment_intent.succeeded",
            "data": {"object": {"id": "pi_test", "object": "payment_intent"}},
        }
    ).encode()
    assert handle_webhook(client, ignored, _sign(ignored, secret), secret, ledger) is None
