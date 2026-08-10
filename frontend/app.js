// ======== НАСТРОЙКА ========
// Домен бэкенда (VPS). Пусто — ссылки ведут на относительные пути.
// Пример: const APP_URL = "https://api.extance.ru";
const APP_URL = "";

// ======== МОДЕЛИ (синхронизируй с config.json бэкенда) ========
const MODELS = [
  { id: "gpt-5.6",   in: 0.08, out: 0.08, prov: "cun · seekai" },
  { id: "opus-5",    in: 0.10, out: 0.10, prov: "tabitoken · cun" },
  { id: "opus-4.8",  in: 0.08, out: 0.08, prov: "tabitoken · cun" },
  { id: "kimi-k2.6", in: 0.05, out: 0.05, prov: "hcnsec · cun" },
  { id: "qwen-max",  in: 0.04, out: 0.04, prov: "cun · hcnsec" },
  { id: "glm-4.6",   in: 0.04, out: 0.04, prov: "cun · seekai" },
  { id: "fable-1",   in: 0.06, out: 0.06, prov: "cun" },
];

// подставляем APP_URL в ссылки и код
(function applyAppUrl() {
  if (!APP_URL) return;
  document.querySelectorAll("a[href*='APP_URL']").forEach(a =>
    a.setAttribute("href", a.getAttribute("href").replaceAll("APP_URL", APP_URL))
  );
  document.querySelectorAll("span.cm, code").forEach(el => {
    if (el.textContent.includes("APP_URL")) el.textContent = el.textContent.replaceAll("APP_URL", APP_URL);
  });
})();

// ======== ТАБЛИЦА ЦЕН ========
(function renderPrices() {
  const body = document.getElementById("priceBody");
  body.innerHTML = MODELS.map(m => `
    <tr>
      <td class="m-name">${m.id}</td>
      <td class="m-price num">$${m.in.toFixed(2)}</td>
      <td class="m-price num">$${m.out.toFixed(2)}</td>
      <td class="m-prov">${m.prov}</td>
    </tr>`).join("");
})();

// ======== SCROLL REVEAL ========
(function scrollReveal() {
  const els = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add("on"); io.unobserve(e.target); } });
    }, { threshold: 0.1 });
    els.forEach(el => io.observe(el));
  } else {
    els.forEach(el => el.classList.add("on"));
  }
})();

// ======== КОПИРОВАНИЕ КОДА (клик по окну) ========
const codeWin = document.querySelector(".code-window pre");
if (codeWin) {
  codeWin.addEventListener("click", async function (ev) {
    const text = this.textContent.replace(/APP_URL/g, APP_URL || "https://api.extance.example").trim();
    try { await navigator.clipboard.writeText(text); } catch (e) {
      const ta = document.createElement("textarea"); ta.value = text;
      document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove();
    }
    const bar = this.closest(".code-window").querySelector(".code-bar .t");
    const old = bar.textContent; bar.textContent = "✓ скопировано";
    setTimeout(() => bar.textContent = old, 1600);
  });
}