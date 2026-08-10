import asyncio

from config import get_config
from core.pricing import get_model_config


class AllProvidersFailed(Exception):
    def __init__(self, errors: list[dict]):
        self.errors = errors
        super().__init__(str(errors))


async def route_chat(model_name: str, payload: dict):
    """Пробует маршруты по приоритету. Возвращает (provider_name, json_response) или кидает ошибку.

    Фолбэк: 429, 5xx и сетевые ошибки -> следующий маршрут.
    4xx (кроме 429) не фолбэкаются — это ошибка запроса/ключа бэкенда.
    """
    from core.providers import call_provider, get_provider

    cfg = get_model_config(model_name)
    if not cfg:
        raise AllProvidersFailed([{"provider": None, "http": 404, "detail": f"unknown model: {model_name}"}])

    routes = cfg.get("routes", [])
    errors = []
    body = dict(payload)
    body.pop("model", None)

    for route in routes:
        provider_name = route["provider"]
        provider = get_provider(provider_name)
        if not provider:
            errors.append({"provider": provider_name, "http": 0, "detail": "provider disabled"})
            continue
        try:
            resp = await call_provider(provider_name, route["model"], body)
            if resp.status_code == 200:
                return provider_name, resp.json()
            if resp.status_code in (400, 401, 403, 404):
                # скорее всего проблема с запросом/ключом бэкенда — фолбэк бесполезен
                errors.append({"provider": provider_name, "http": resp.status_code, "detail": resp.text[:300]})
                break
            errors.append({"provider": provider_name, "http": resp.status_code, "detail": resp.text[:200]})
        except asyncio.TimeoutError:
            errors.append({"provider": provider_name, "http": 0, "detail": "timeout"})
        except Exception as e:
            errors.append({"provider": provider_name, "http": 0, "detail": str(e)[:200]})

    raise AllProvidersFailed(errors)
