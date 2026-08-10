import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta

import aiosqlite

DB_PATH = "gpt_proxy.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    balance REAL NOT NULL DEFAULT 0,
    is_admin INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS api_keys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    key_hash TEXT UNIQUE NOT NULL,
    key_prefix TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_used TEXT,
    disabled INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    type TEXT NOT NULL,
    description TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS usage_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    key_id INTEGER NOT NULL,
    model TEXT NOT NULL,
    prompt_tokens INTEGER NOT NULL,
    completion_tokens INTEGER NOT NULL,
    cost REAL NOT NULL,
    provider TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        await db.commit()


def hash_password(password: str) -> str:
    salt = secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
        return secrets.compare_digest(calc, digest)
    except Exception:
        return False


def hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


def generate_api_key() -> str:
    return "sk-" + secrets.token_hex(24)


# ---------- users ----------

async def create_user(username: str, password: str, is_admin: int = 0) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO users (username, password_hash, is_admin) VALUES (?, ?, ?)",
            (username, hash_password(password), is_admin),
        )
        await db.commit()
        return {"id": cur.lastrowid, "username": username, "is_admin": is_admin}


async def get_user_by_username(username: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE username = ?", (username,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def get_user_by_id(user_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def add_balance(user_id: int, amount: float, description: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amount, user_id))
        await db.execute(
            "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
            (user_id, amount, "credit", description),
        )
        await db.commit()


async def deduct_balance(user_id: int, amount: float, description: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET balance = balance - ? WHERE id = ?", (amount, user_id))
        await db.execute(
            "INSERT INTO transactions (user_id, amount, type, description) VALUES (?, ?, ?, ?)",
            (user_id, -amount, "debit", description),
        )
        await db.commit()


async def set_balance(user_id: int, amount: float):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET balance = ? WHERE id = ?", (amount, user_id))
        await db.commit()


async def set_user_active(user_id: int, active: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET active = ? WHERE id = ?", (active, user_id))
        await db.commit()


async def list_users() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT id, username, balance, is_admin, active, created_at FROM users ORDER BY id DESC"
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


# ---------- api keys ----------

async def create_api_key(user_id: int) -> dict:
    raw = generate_api_key()
    prefix = raw[:12] + "..."
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO api_keys (user_id, key_hash, key_prefix) VALUES (?, ?, ?)",
            (user_id, hash_key(raw), prefix),
        )
        await db.commit()
    return {"key": raw, "prefix": prefix}


async def get_key_by_hash(key_hash: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM api_keys WHERE key_hash = ?", (key_hash,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def list_user_keys(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT id, key_prefix, created_at, last_used, disabled FROM api_keys WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def disable_api_key(key_id: int, user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE api_keys SET disabled = 1 WHERE id = ? AND user_id = ?", (key_id, user_id))
        await db.commit()


async def touch_key(key_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE api_keys SET last_used = datetime('now') WHERE id = ?", (key_id,))
        await db.commit()


# ---------- usage / transactions ----------

async def log_usage(user_id: int, key_id: int, model: str,
                    prompt_tokens: int, completion_tokens: int,
                    cost: float, provider: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO usage_log (user_id, key_id, model, prompt_tokens, completion_tokens, cost, provider) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, key_id, model, prompt_tokens, completion_tokens, cost, provider),
        )
        await db.commit()


async def get_user_usage(user_id: int, days: int = 1) -> dict:
    since = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT COALESCE(SUM(prompt_tokens),0) AS pt, COALESCE(SUM(completion_tokens),0) AS ct, "
            "COALESCE(SUM(cost),0) AS cost, COUNT(*) AS reqs FROM usage_log "
            "WHERE user_id = ? AND created_at >= ?",
            (user_id, since),
        )
        row = await cur.fetchone()
        return dict(row)


async def get_user_transactions(user_id: int, limit: int = 50) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT * FROM transactions WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def get_usage_daily(user_id: int, days: int = 7) -> list[dict]:
    """Суммарный usage по дням за последние N дней: [{day, tokens, cost, reqs}]."""
    since = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT substr(created_at,1,10) AS day, "
            "COALESCE(SUM(prompt_tokens + completion_tokens),0) AS tokens, "
            "COALESCE(SUM(cost),0) AS cost, COUNT(*) AS reqs "
            "FROM usage_log WHERE user_id = ? AND created_at >= ? "
            "GROUP BY day ORDER BY day",
            (user_id, since),
        )
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_all_usage(days: int = 1) -> dict:
    since = (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            "SELECT COALESCE(SUM(prompt_tokens),0) AS pt, COALESCE(SUM(completion_tokens),0) AS ct, "
            "COALESCE(SUM(cost),0) AS cost, COUNT(*) AS reqs FROM usage_log WHERE created_at >= ?",
            (since,),
        )
        row = await cur.fetchone()
        return dict(row)


# ---------- sessions ----------

async def create_session(user_id: int) -> str:
    token = secrets.token_hex(24)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, user_id))
        await db.commit()
    return token


async def get_session(token: str) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM sessions WHERE token = ?", (token,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def delete_session(token: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM sessions WHERE token = ?", (token,))
        await db.commit()
