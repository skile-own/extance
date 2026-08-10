// ======== EXTANCE: общее ядро ========
// APP_URL — домен бэкенда (VPS). Пусто = тот же хост (локальная разработка).
// Пример: const APP_URL = "https://api.extance.ru";
const APP_URL = "";

function toast(msg, ok = false) {
  const t = document.createElement("div");
  t.className = "toast" + (ok ? " ok" : "");
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => { t.style.opacity = "0"; setTimeout(() => t.remove(), 300); }, 2600);
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function logout() {
  await fetch((APP_URL || "") + "/api/logout", { method: "POST", credentials: "include" });
  location.href = "/";
}

// низкоуровневый fetch с обработкой ошибок и 401-редиректом
async function request(url, opts = {}) {
  const r = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    credentials: "include",
    ...opts,
  });
  if (r.status === 401 && !url.includes("/api/login")) {
    location.href = "/login";
    throw new Error("unauthorized");
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || JSON.stringify(data));
  return data;
}

// /api/* — кабинет
function api(path, opts) {
  return request((APP_URL || "") + "/api" + path, opts);
}

// /admin/* — админка
function adminApi(path, opts) {
  return request((APP_URL || "") + "/admin" + path, opts);
}

// подстановка APP_URL в статический HTML (примеры кода)
(function applyAppUrl() {
  if (!APP_URL) return;
  document.querySelectorAll("span.cm, code").forEach(el => {
    if (el.textContent.includes("APP_URL")) el.textContent = el.textContent.replaceAll("APP_URL", APP_URL);
  });
})();