from config import get_config


def get_model_config(model_name: str) -> dict | None:
    return get_config().get("models", {}).get(model_name)


def list_models() -> list[str]:
    return list(get_config().get("models", {}).keys())


def calc_cost(model_name: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Стоимость запроса в USD-кредитах по розничным ценам из конфига."""
    cfg = get_model_config(model_name)
    if not cfg:
        return 0.0
    price = cfg.get("price", {"input": 0, "output": 0})
    cost = (prompt_tokens / 1_000_000) * price.get("input", 0) \
         + (completion_tokens / 1_000_000) * price.get("output", 0)
    return round(cost, 8)
