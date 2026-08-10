from fastapi import HTTPException, Request

import db


async def resolve_api_key(request: Request) -> tuple[dict, dict]:
    """Возвращает (user, api_key) или кидает 401/402/403."""
    auth = request.headers.get("Authorization", "")
    token = auth.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Missing API key. Use: Authorization: Bearer sk-...")

    key = await db.get_key_by_hash(db.hash_key(token))
    if not key:
        raise HTTPException(status_code=401, detail="Invalid API key")
    if key["disabled"]:
        raise HTTPException(status_code=401, detail="API key disabled")

    user = await db.get_user_by_id(key["user_id"])
    if not user or not user["active"]:
        raise HTTPException(status_code=403, detail="Account disabled")

    if user["balance"] < 0.01:
        raise HTTPException(status_code=402, detail="Insufficient balance. Top up at /dashboard")

    return user, key


async def get_current_user(request: Request) -> dict | None:
    token = request.cookies.get("session")
    if not token:
        return None
    session = await db.get_session(token)
    if not session:
        return None
    return await db.get_user_by_id(session["user_id"])
