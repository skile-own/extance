# Extance

OpenAI-совместимый API-прокси к нейросетям (GPT-5.6, Claude Opus, Kimi, Qwen, GLM) с балансами юзеров, пополнением через CryptoBot и маршрутизацией по нескольким upstream-провайдерам с фолбэком.

**🌐 Живой лендинг:** https://frontend-rouge-beta-99.vercel.app

## Стек

- FastAPI + httpx (async)
- SQLite (aiosqlite)
- CryptoBot (инвойсы в USD, поллинг/вебхук)
- Jinja2 фронт (лендинг, кабинет, админка, API docs)

## Запуск

```bash
python -m venv venv
./venv/Scripts/pip install -r requirements.txt
cp config.example.json config.json   # впиши ключи
./venv/Scripts/python -m uvicorn main:app --port 8000
```

Админка: `admin` / пароль из `config.json` (поменяй!).

## Структура

```
main.py               — приложение, страницы
config.json           — провайдеры, модели, цены, CryptoBot (не в git!)
db.py                 — SQLite: юзеры, API-ключи, транзакции, usage
core/
  providers.py        — клиенты upstream (CUN/SeekAI/HCNSEC/Tabitoken)
  router.py           — маршрутизация по модели + фолбэк (429/5xx/таймаут)
  pricing.py          — стоимость по токенам
  cryptobot.py        — инвойсы, поллинг оплат
  api_auth.py         — проверка ключей/баланса
routers/
  api.py              — /v1/models, /v1/chat/completions (+ SSE streaming)
  account.py          — регистрация, ключи, баланс, инвойсы
  admin.py            — админка (юзеры, тест провайдеров, цены)
static/, templates/   — фронт Extance
```

## API

```python
from openai import OpenAI
client = OpenAI(base_url="https://HOST/v1", api_key="sk-...")
resp = client.chat.completions.create(model="gpt-5.6", messages=[...])
```

## Деплой

НЕ Vercel/Serverless — нужен VPS (SQLite + фоновый поллинг). uvicorn под systemd или docker.
