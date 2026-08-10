import hashlib
import hmac
import logging

import httpx

from config import get_config

log = logging.getLogger("cryptobot")

CRYPTOBOT_API = "https://pay.crypt.bot/api"


def _headers():
    cfg = get_config().get("cryptobot", {})
    token = cfg.get("api_token", "")
    return {"Crypto-Pay-API-Token": token, "Content-Type": "application/json"}


async def _post(method: str, json_body: dict | None = None) -> dict:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(f"{CRYPTOBOT_API}/{method}", json=json_body or {}, headers=_headers())
        try:
            data = r.json()
        except Exception:
            data = {"ok": False, "error": {"code": 0, "name": "BadResponse", "description": r.text[:200]}}
        if not data.get("ok"):
            err = data.get("error", {})
            raise RuntimeError(f"CryptoBot {method} failed: {err.get('name')} {err.get('description')}")
        return data["result"]


async def create_invoice(user_id: int, amount_usd: float) -> dict:
    """Создаёт фиатный инвойс в USD. Возвращает invoice_id, pay_url, status."""
    cfg = get_config().get("cryptobot", {})
    result = await _post("createInvoice", {
        "asset": cfg.get("asset", "USDT"),
        "amount": f"{amount_usd:.2f}",
        "currency_type": "fiat",
        "fiat": cfg.get("fiat", "USD"),
        "payload": f"u{user_id}",
        "description": f"Top up {amount_usd:.2f} credits",
    })
    return {
        "id": result["invoice_id"],
        "pay_url": result["pay_url"],
        "status": result["status"],
        "amount": result.get("amount"),
    }


async def process_invoice(invoice: dict) -> dict | None:
    """Обрабатывает оплаченный инвойс: начисляет баланс. Возвращает (user_id, amount) или None."""
    import db

    payload = invoice.get("payload", "")
    if not payload.startswith("u"):
        return None
    try:
        user_id = int(payload[1:])
    except ValueError:
        return None

    # сумма в USD (инвойс фиатный). если нет amount_usd — берём amount крипты.
    amount = invoice.get("amount_usd") or invoice.get("amount")
    if not amount:
        return None
    amount = float(amount)

    await db.add_balance(user_id, amount, f"CryptoBot invoice {invoice.get('invoice_id')}")
    log.info("credited %.2f credits to user %s (invoice %s)", amount, user_id, invoice.get("invoice_id"))
    return {"user_id": user_id, "amount": amount}


async def get_updates(offset: int = 0) -> list[dict]:
    result = await _post("getUpdates", {"offset": offset, "allowed_updates": ["invoice_paid"]})
    return result if isinstance(result, list) else []


async def set_webhook(url: str, secret: str) -> dict:
    return await _post("setWebhookInfo", {"url": url, "secret_token": secret})


def verify_signature(body: bytes, signature: str) -> bool:
    secret = get_config().get("cryptobot", {}).get("webhook_secret", "")
    if not secret:
        return False
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


async def poll_loop():
    """Фоновая задача: поллинг оплаченных инвойсов. Работает только в режиме 'poll'."""
    import asyncio

    cfg = get_config().get("cryptobot", {})
    if cfg.get("mode", "poll") != "poll":
        return
    offset = 0
    while True:
        try:
            updates = await get_updates(offset)
            for upd in updates:
                offset = max(offset, upd.get("update_id", 0) + 1)
                if upd.get("update_type") == "invoice_paid":
                    inv = upd.get("payload", {})
                    if isinstance(inv, dict) and inv.get("status") == "paid":
                        await process_invoice(inv)
        except Exception as e:
            log.warning("poll_loop error: %s", e)
        await asyncio.sleep(5)