// ======== EXTANCE: кабинет ========
let invPoll = null;
let newKeyValue = "";

async function loadDash() {
  try {
    const me = await api("/me");
    document.getElementById("balance").textContent = me.balance.toFixed(4);
    document.getElementById("reqs").textContent = me.usage_today?.reqs ?? 0;
    document.getElementById("tokens").textContent = (me.usage_today?.pt ?? 0) + (me.usage_today?.ct ?? 0);
    document.getElementById("spent").textContent = (me.usage_today?.cost ?? 0).toFixed(4);
    if (me.is_admin) document.getElementById("adminLink").style.display = "";
  } catch (e) { /* 401 уже редиректит */ }
}

async function loadKeys() {
  try {
    const keys = await api("/keys");
    const body = document.getElementById("keysBody");
    if (!keys.length) { body.innerHTML = '<tr><td colspan="4" class="muted">Нет ключей — создай первый</td></tr>'; return; }
    body.innerHTML = keys.map(k => `<tr>
      <td class="mono">${esc(k.key_prefix)}</td>
      <td>${(k.created_at || "").slice(0, 10)}</td>
      <td>${k.disabled ? '<span class="status-bad">отключён</span>' : '<span class="status-ok">активен</span>'}</td>
      <td>${k.disabled ? "" : `<button class="btn btn-sm btn-danger" onclick="delKey(${k.id})">Удалить</button>`}</td>
    </tr>`).join("");
  } catch (e) {}
}

async function loadTx() {
  try {
    const tx = await api("/transactions");
    const body = document.getElementById("txBody");
    if (!tx.length) { body.innerHTML = '<tr><td colspan="4" class="muted">Пока пусто</td></tr>'; return; }
    body.innerHTML = tx.slice(0, 25).map(t => `<tr>
      <td>${(t.created_at || "").slice(0, 16)}</td>
      <td>${t.type === "credit" ? "пополнение" : "списание"}</td>
      <td class="mono ${t.amount >= 0 ? "positive" : "negative"}">${t.amount >= 0 ? "+" : ""}${t.amount.toFixed(4)}</td>
      <td class="muted">${esc(t.description || "")}</td>
    </tr>`).join("");
  } catch (e) {}
}

async function createKey() {
  try {
    const res = await api("/keys", { method: "POST" });
    newKeyValue = res.key;
    const box = document.getElementById("newKey");
    box.style.display = "block"; box.textContent = res.key;
    document.getElementById("copyNew").style.display = "inline-block";
    toast("Ключ создан — сохрани, он виден один раз!", true);
    loadKeys();
  } catch (e) { toast(e.message); }
}

async function copyNewKey() {
  try { await navigator.clipboard.writeText(newKeyValue); toast("Ключ скопирован", true); }
  catch (e) { prompt("Скопируй вручную:", newKeyValue); }
}

async function delKey(id) {
  if (!confirm("Удалить ключ?")) return;
  await api("/keys/" + id, { method: "DELETE" });
  loadKeys();
}

async function makeInvoice() {
  const amount = parseFloat(document.getElementById("amount").value) || 10;
  try {
    const inv = await api("/billing/invoice", { method: "POST", body: JSON.stringify({ amount }) });
    document.getElementById("invoiceBox").style.display = "block";
    document.getElementById("invoiceUrl").textContent = inv.pay_url;
    document.getElementById("invStatus").textContent = "Ожидаем оплату…";
    if (invPoll) clearInterval(invPoll);
    invPoll = setInterval(async () => {
      try {
        const me = await api("/me");
        clearInterval(invPoll);
        document.getElementById("invStatus").textContent = "Оплачено ✅";
        loadDash(); loadTx();
      } catch (e) {}
    }, 4000);
  } catch (e) { toast(e.message); }
}

// ---------- график расхода за 7 дней ----------
async function loadChart() {
  try {
    const data = await api("/usage/daily");
    const svg = document.getElementById("usageChart");
    if (!data || !data.length) {
      svg.innerHTML = '<text x="50%" y="50%" text-anchor="middle" fill="var(--faint)" font-size="12" font-family="monospace">нет данных</text>';
      return;
    }
    const W = 900, H = 140, P = 10;
    const max = Math.max(...data.map(d => d.tokens), 1);
    const step = (W - P * 2) / Math.max(data.length - 1, 1);
    const pts = data.map((d, i) => [P + i * step, H - P - (d.tokens / max) * (H - P * 2)]);
    const area = `M ${pts[0][0]} ${H - P} L ` + pts.map(p => p.join(" ")).join(" L ") + ` L ${pts[pts.length - 1][0]} ${H - P} Z`;
    const line = pts.map(p => p.join(" ")).join(" L ");
    const dots = data.map((d, i) => `<circle class="dot" cx="${pts[i][0]}" cy="${pts[i][1]}" r="3"/>`).join("");
    const labels = data.map((d, i) => `<text class="lbl" x="${pts[i][0]}" y="${H - 2}" text-anchor="middle">${d.day ? d.day.slice(5) : ""}</text>`).join("");
    svg.innerHTML = `
      <defs><linearGradient id="gradArea" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#ff2d3f" stop-opacity=".22"/>
        <stop offset="100%" stop-color="#ff2d3f" stop-opacity="0"/>
      </linearGradient></defs>
      <path class="area" d="${area}"/>
      <path class="line" d="${line}"/>
      ${dots}${labels}`;
  } catch (e) {}
}

loadDash(); loadKeys(); loadTx(); loadChart();