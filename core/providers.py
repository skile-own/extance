import httpx
from config import get_config

_client_cache = {}


def get_provider(name: str) -> dict | None:
    providers = get_config().get("providers", {})
    p = providers.get(name)
    if p and p.get("enabled", True):
        return p
    return None


def get_provider_names() -> list[str]:
    return list(get_config().get("providers", {}).keys())


def _client(base_url: str) -> httpx.AsyncClient:
    if base_url not in _client_cache:
        _client_cache[base_url] = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(120.0, connect=15.0),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )
    return _client_cache[base_url]


async def call_provider(provider_name: str, model: str, payload: dict) -> httpx.Response:
    """Отправляет запрос к бэкенду. Возвращает httpx.Response (2xx/4xx/5xx) или кидает исключение."""
    provider = get_provider(provider_name)
    if not provider:
        raise RuntimeError(f"provider '{provider_name}' disabled or missing")

    headers = {
        "Authorization": f"Bearer {provider['api_key']}",
        "Content-Type": "application/json",
    }
    body = dict(payload)
    body["model"] = model

    client = _client(provider["base_url"])
    return await client.post("/chat/completions", json=body, headers=headers)


async def test_provider_connection(provider_name: str, model: str) -> dict:
    """Минимальный тест ключа бэкенда: один запрос 'ping'."""
    provider = get_provider(provider_name)
    if not provider:
        return {"provider": provider_name, "model": model, "status": "disabled"}

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "ping. reply with exactly: pong"}],
        "max_tokens": 5,
        "stream": False,
    }
    try:
        resp = await call_provider(provider_name, model, payload)
        if resp.status_code == 200:
            try:
                content = resp.json()["choices"][0]["message"]["content"]
            except Exception:
                content = ""
            return {"provider": provider_name, "model": model, "status": "ok",
                    "http": 200, "reply": content.strip()[:60]}
        return {"provider": provider_name, "model": model, "status": "error", "http": resp.status_code,
                "detail": resp.text[:200]}
    except Exception as e:
        return {"provider": provider_name, "model": model, "status": "exception", "detail": str(e)[:200]}
