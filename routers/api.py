import json
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

import db
from config import get_config
from core.api_auth import resolve_api_key
from core.pricing import calc_cost, get_model_config, list_models
from core.router import AllProvidersFailed, route_chat

router = APIRouter(prefix="/v1")


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    temperature: float | None = None
    top_p: float | None = None
    max_tokens: int | None = None
    stream: bool = False


@router.get("/models")
async def models():
    return {"object": "list", "data": [
        {"id": m, "object": "model", "created": int(time.time()), "owned_by": "anyproxy"}
        for m in list_models()
    ]}


@router.post("/chat/completions")
async def chat_completions(req: ChatRequest, request: Request):
    user, api_key = await resolve_api_key(request)
    cfg = get_model_config(req.model)
    if not cfg:
        raise HTTPException(status_code=404, detail=f"Unknown model: {req.model}")

    if req.stream:
        return await _stream(req, user, api_key)

    payload = {"model": req.model, "messages": [m.model_dump() for m in req.messages]}
    if req.temperature is not None:
        payload["temperature"] = req.temperature
    if req.top_p is not None:
        payload["top_p"] = req.top_p
    if req.max_tokens is not None:
        payload["max_tokens"] = req.max_tokens
    payload["stream"] = False

    try:
        provider, data = await route_chat(req.model, payload)
    except AllProvidersFailed as e:
        detail = "; ".join(f"{err.get('provider')}: {err.get('http')} {err.get('detail')}" for err in e.errors)
        raise HTTPException(status_code=502, detail=f"All upstream providers failed. {detail}")

    usage = data.get("usage")
    if not usage:
        prompt_tokens = sum(len(m.content) for m in req.messages) // 4
        completion_tokens = len(data.get("choices", [{}])[0].get("message", {}).get("content", "")) // 4
    else:
        prompt_tokens = usage.get("prompt_tokens", 0)
        completion_tokens = usage.get("completion_tokens", 0)

    cost = calc_cost(req.model, prompt_tokens, completion_tokens)
    await db.deduct_balance(user["id"], cost, f"chat {req.model} via {provider}")
    await db.log_usage(user["id"], api_key["id"], req.model, prompt_tokens, completion_tokens, cost, provider)
    await db.touch_key(api_key["id"])

    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:24]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": req.model,
        "choices": data.get("choices", []),
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


async def _stream(req: ChatRequest, user: dict, api_key: dict):
    from core.providers import _client, get_provider

    cfg = get_model_config(req.model)
    routes = cfg.get("routes", [])

    async def generator():
        from core.router import AllProvidersFailed
        from core.providers import get_provider as _gp, _client as _cl

        body = {"model": req.model, "messages": [m.model_dump() for m in req.messages], "stream": True}
        if req.temperature is not None:
            body["temperature"] = req.temperature
        if req.top_p is not None:
            body["top_p"] = req.top_p
        if req.max_tokens is not None:
            body["max_tokens"] = req.max_tokens

        errors = []
        sent_any = False
        prompt_tokens = completion_tokens = 0
        used_provider = None

        for route in routes:
            provider = _gp(route["provider"])
            if not provider:
                errors.append({"provider": route["provider"], "http": 0, "detail": "disabled"})
                continue
            headers = {"Authorization": f"Bearer {provider['api_key']}", "Content-Type": "application/json"}
            up_body = dict(body)
            up_body["model"] = route["model"]
            try:
                async with _cl(provider["base_url"]).stream(
                    "POST", "/chat/completions", json=up_body, headers=headers
                ) as r:
                    if r.status_code == 200:
                        used_provider = route["provider"]
                        async for raw in r.aiter_bytes():
                            sent_any = True
                            # парсим usage из SSE-чанков, чтобы списать точную цену
                            try:
                                text = raw.decode("utf-8", "ignore")
                                for line in text.splitlines():
                                    if line.startswith("data: "):
                                        d = line[6:]
                                        if d == "[DONE]":
                                            continue
                                        obj = json.loads(d)
                                        u = obj.get("usage")
                                        if u:
                                            prompt_tokens = u.get("prompt_tokens", 0)
                                            completion_tokens = u.get("completion_tokens", 0)
                            except Exception:
                                pass
                            yield raw
                        break  # успешно стримим, выходим из цикла маршрутов
                    else:
                        errors.append({"provider": route["provider"], "http": r.status_code, "detail": (await r.aread())[:200].decode("utf-8", "ignore")})
            except Exception as e:
                errors.append({"provider": route["provider"], "http": 0, "detail": str(e)[:200]})

        if not sent_any:
            detail = "; ".join(f"{e.get('provider')}: {e.get('http')} {e.get('detail')}" for e in errors)
            yield f'data: {{"error": "All upstream providers failed. {json.dumps(detail)}"}}\n\n'

        # списание после окончания потока
        if prompt_tokens == 0 and completion_tokens == 0:
            prompt_tokens = sum(len(m.content) for m in req.messages) // 4
            completion_tokens = 0
        cost = calc_cost(req.model, prompt_tokens, completion_tokens)
        try:
            await db.deduct_balance(user["id"], cost, f"chat stream {req.model} via {used_provider}")
            await db.log_usage(user["id"], api_key["id"], req.model, prompt_tokens, completion_tokens, cost, used_provider or "none")
            await db.touch_key(api_key["id"])
        except Exception:
            pass

    return StreamingResponse(generator(), media_type="text/event-stream")