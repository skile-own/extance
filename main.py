import asyncio
import logging

import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import db
from config import get_config
from core.api_auth import get_current_user
from core.cryptobot import poll_loop
from core.pricing import list_models
from routers import account, admin, api

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("main")

app = FastAPI(title="Extance")

# CORS: фронт живёт отдельно (Vercel), API — на бэкенде
_cfg = get_config()
_front = _cfg.get("app", {}).get("frontend_url", "")
if _front:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[_front],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

app.include_router(api.router)
app.include_router(account.router)
app.include_router(admin.router)


def host_for_display(request: Request) -> str:
    base = str(request.base_url).rstrip("/")
    # убираем схему для читаемости
    return base.replace("http://", "").replace("https://", "")


async def render(request: Request, template: str, **ctx):
    user = await get_current_user(request)
    models = []
    for m in list_models():
        cfg = get_config()["models"][m]
        models.append({
            "id": m,
            "price": cfg["price"],
            "providers": [r["provider"] for r in cfg["routes"]],
        })
    ctx.update(user=user, models=models, host=host_for_display(request))
    return templates.TemplateResponse(request, template, ctx)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return await render(request, "index.html")


@app.get("/docs", response_class=HTMLResponse)
async def docs(request: Request):
    return await render(request, "docs.html")


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if await get_current_user(request):
        return RedirectResponse("/dashboard")
    return await render(request, "auth.html", mode="login")


@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    if await get_current_user(request):
        return RedirectResponse("/dashboard")
    return await render(request, "auth.html", mode="register")


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    user = await get_current_user(request)
    if not user:
        return RedirectResponse("/login")
    return await render(request, "dashboard.html")


@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    user = await get_current_user(request)
    if not user or not user["is_admin"]:
        return RedirectResponse("/")
    return await render(request, "admin.html")


async def ensure_admin():
    cfg = get_config().get("admin", {})
    username = cfg.get("username", "admin")
    password = cfg.get("password", "changeme")
    if not await db.get_user_by_username(username):
        await db.create_user(username, password, is_admin=1)
        log.info("created admin user '%s'", username)


@app.on_event("startup")
async def on_startup():
    await db.init_db()
    await ensure_admin()
    asyncio.create_task(poll_loop())
    log.info("AnyProxy started")


if __name__ == "__main__":
    cfg = get_config().get("app", {})
    uvicorn.run(app, host=cfg.get("host", "127.0.0.1"), port=cfg.get("port", 8000), log_level="info")