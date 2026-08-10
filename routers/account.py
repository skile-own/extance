from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

import db
from config import get_config
from core.api_auth import get_current_user
from core.cryptobot import create_invoice, process_invoice, verify_signature

router = APIRouter(prefix="/api")


def _cookie_kwargs():
    """Куки под кросс-домен: в проде (https) SameSite=None + Secure, локально — lax."""
    from config import get_config as _gc
    secure = _gc().get("app", {}).get("cookie_secure", False)
    return {"httponly": True, "samesite": "none" if secure else "lax", "secure": secure}


class RegisterReq(BaseModel):
    username: str
    password: str


class LoginReq(BaseModel):
    username: str
    password: str


class InvoiceReq(BaseModel):
    amount: float


# ---------- auth ----------

@router.post("/register")
async def register(req: RegisterReq, response: Response):
    if not get_config().get("app", {}).get("allow_registration", True):
        raise HTTPException(status_code=403, detail="Registration is closed")
    username = req.username.strip()
    if len(username) < 3 or len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Username >= 3 chars, password >= 6 chars")
    if await db.get_user_by_username(username):
        raise HTTPException(status_code=409, detail="Username already taken")
    user = await db.create_user(username, req.password)
    token = await db.create_session(user["id"])
    response.set_cookie("session", token, **_cookie_kwargs())
    return {"id": user["id"], "username": user["username"]}


@router.post("/login")
async def login(req: LoginReq, response: Response):
    user = await db.get_user_by_username(req.username.strip())
    if not user or not db.verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user["active"]:
        raise HTTPException(status_code=403, detail="Account disabled")
    token = await db.create_session(user["id"])
    response.set_cookie("session", token, **_cookie_kwargs())
    return {"id": user["id"], "username": user["username"], "is_admin": user["is_admin"]}


@router.post("/logout")
async def logout(request: Request, response: Response):
    token = request.cookies.get("session")
    if token:
        await db.delete_session(token)
    response.delete_cookie("session")
    return {"ok": True}


# ---------- account ----------

@router.get("/me")
async def me(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    usage = await db.get_user_usage(user["id"], days=1)
    return {
        "id": user["id"],
        "username": user["username"],
        "balance": round(user["balance"], 6),
        "is_admin": user["is_admin"],
        "usage_today": usage,
    }


# ---------- api keys ----------

@router.get("/keys")
async def list_keys(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    return await db.list_user_keys(user["id"])


@router.post("/keys")
async def create_key(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    result = await db.create_api_key(user["id"])
    return {"key": result["key"], "prefix": result["prefix"]}


@router.delete("/keys/{key_id}")
async def delete_key(key_id: int, request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    await db.disable_api_key(key_id, user["id"])
    return {"ok": True}


# ---------- transactions / usage ----------

@router.get("/usage/daily")
async def usage_daily(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    return await db.get_usage_daily(user["id"], days=7)

@router.get("/transactions")
async def transactions(request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    return await db.get_user_transactions(user["id"])


# ---------- billing ----------

@router.post("/billing/invoice")
async def billing_invoice(req: InvoiceReq, request: Request):
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not logged in")
    if req.amount < 1 or req.amount > 10000:
        raise HTTPException(status_code=400, detail="Amount must be 1..10000 USD")
    try:
        inv = await create_invoice(user["id"], req.amount)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"CryptoBot error: {e}")
    return inv


# ---------- crypto bot webhook ----------

@router.post("/webhook/cryptobot")
async def cryptobot_webhook(request: Request):
    body = await request.body()
    signature = request.headers.get("X-Crypto-Pay-Signature", "")
    if not verify_signature(body, signature):
        raise HTTPException(status_code=401, detail="Bad signature")
    import json
    try:
        data = json.loads(body)
    except Exception:
        raise HTTPException(status_code=400, detail="Bad JSON")
    update = data.get("update", data)
    if update.get("update_type") == "invoice_paid":
        inv = update.get("payload", {})
        if isinstance(inv, dict) and inv.get("status") == "paid":
            await process_invoice(inv)
    return {"ok": True}