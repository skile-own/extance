import asyncio

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

import db
from config import get_config, reload_config
from core.api_auth import get_current_user
from core.providers import test_provider_connection
from core.pricing import list_models

router = APIRouter(prefix="/admin")


async def require_admin(request: Request) -> dict:
    user = await get_current_user(request)
    if not user or not user["is_admin"]:
        raise HTTPException(status_code=403, detail="Admin only")
    return user


class SetBalanceReq(BaseModel):
    balance: float


class ToggleReq(BaseModel):
    active: bool


class CreateUserReq(BaseModel):
    username: str
    password: str
    balance: float = 0.0


@router.get("/stats")
async def stats(request: Request):
    await require_admin(request)
    users = await db.list_users()
    usage_today = await db.get_all_usage(days=1)
    usage_week = await db.get_all_usage(days=7)
    return {
        "users": users,
        "usage_today": usage_today,
        "usage_week": usage_week,
        "models": list_models(),
    }


@router.post("/users")
async def admin_create_user(req: CreateUserReq, request: Request):
    await require_admin(request)
    if await db.get_user_by_username(req.username.strip()):
        raise HTTPException(status_code=409, detail="Username exists")
    user = await db.create_user(req.username, req.password)
    if req.balance:
        await db.add_balance(user["id"], req.balance, "manual credit by admin")
    return {"id": user["id"], "username": user["username"], "balance": req.balance}


@router.post("/users/{user_id}/balance")
async def admin_set_balance(user_id: int, req: SetBalanceReq, request: Request):
    await require_admin(request)
    if not await db.get_user_by_id(user_id):
        raise HTTPException(status_code=404, detail="No user")
    await db.set_balance(user_id, req.balance)
    return {"ok": True}


@router.post("/users/{user_id}/toggle")
async def admin_toggle_user(user_id: int, req: ToggleReq, request: Request):
    await require_admin(request)
    if not await db.get_user_by_id(user_id):
        raise HTTPException(status_code=404, detail="No user")
    await db.set_user_active(user_id, 1 if req.active else 0)
    return {"ok": True}


@router.post("/reload")
async def admin_reload(request: Request):
    await require_admin(request)
    reload_config()
    return {"ok": True, "config": get_config()}


@router.post("/test-providers")
async def admin_test_providers(request: Request):
    """Проверяет каждый маршрут каждой модели одним запросом. Может занять время."""
    await require_admin(request)
    results = []
    for model in list_models():
        for route in get_config()["models"][model]["routes"]:
            results.append(await test_provider_connection(route["provider"], route["model"]))
    return results