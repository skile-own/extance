// ======== EXTANCE: админка ========

async function loadStats() {
  try {
    const s = await adminApi("/stats");
    document.getElementById("uCount").textContent = s.users?.length ?? 0;
    document.getElementById("aReqs").textContent = s.usage_today?.reqs ?? 0;
    document.getElementById("aTokens").textContent = ((s.usage_today?.pt ?? 0) + (s.usage_today?.ct ?? 0)).toLocaleString();
    document.getElementById("aSpent").textContent = (s.usage_today?.cost ?? 0).toFixed(4);
    const body = document.getElementById("usersBody");
    body.innerHTML = (s.users || []).map(u => `<tr>
      <td>${u.id}</td>
      <td>${esc(u.username)}</td>
      <td class="mono positive">$${u.balance.toFixed(4)}</td>
      <td>${(u.created_at || "").slice(0, 10)}</td>
      <td>${u.active ? '<span class="status-ok">активен</span>' : '<span class="status-bad">заблокирован</span>'}</td>
      <td class="admin-cells">
        <input type="number" step="0.01" value="${u.balance.toFixed(2)}" id="bal_${u.id}">
        <button class="btn btn-sm" onclick="setBal(${u.id})">OK</button>
      </td>
      <td><button class="btn btn-sm" onclick="toggleUser(${u.id}, ${u.active ? 0 : 1})">${u.active ? "Блок" : "Разблок"}</button></td>
    </tr>`).join("");
  } catch (e) { toast(e.message); }
}

async function adminCreateUser() {
  try {
    await adminApi("/users", { method: "POST", body: JSON.stringify({
      username: document.getElementById("nu_user").value,
      password: document.getElementById("nu_pass").value,
      balance: parseFloat(document.getElementById("nu_bal").value) || 0,
    })});
    toast("Юзер создан", true); loadStats();
  } catch (e) { toast(e.message); }
}

async function setBal(id) {
  const v = parseFloat(document.getElementById("bal_" + id).value);
  try {
    await adminApi(`/users/${id}/balance`, { method: "POST", body: JSON.stringify({ balance: v }) });
    toast("Баланс обновлён", true); loadStats();
  } catch (e) { toast(e.message); }
}

async function toggleUser(id, active) {
  await adminApi(`/users/${id}/toggle`, { method: "POST", body: JSON.stringify({ active: !!active }) });
  loadStats();
}

async function testProviders() {
  const box = document.getElementById("testResults");
  box.innerHTML = '<p class="muted">Тестируем… может занять минуту</p>';
  try {
    const res = await adminApi("/test-providers", { method: "POST" });
    box.innerHTML = res.map(r => `<div class="test-row">
      <span class="dot ${r.status === "ok" ? "g" : "r"}"></span>
      <code>${esc(r.provider)}</code>
      <code>${esc(r.model)}</code>
      <span class="muted">${r.status === "ok" ? "✓ " + esc(r.reply || "") : r.status + " " + esc(r.detail || "")}</span>
    </div>`).join("");
  } catch (e) { box.innerHTML = '<p class="muted">Ошибка: ' + esc(e.message) + '</p>'; }
}

loadStats();