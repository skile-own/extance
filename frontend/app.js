// ======== НАСТРОЙКА ========
// Домен бэкенда (VPS). Сейчас пусто — ссылки ведут на относительные пути.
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
  document.querySelectorAll("pre").forEach(el =>
    el.innerHTML = el.innerHTML.replaceAll("APP_URL", APP_URL)
  );
})();

// ======== КАРТОЧКИ МОДЕЛЕЙ ========
(function renderModels() {
  const grid = document.getElementById("modelsGrid");
  grid.innerHTML = MODELS.map(m => `
    <div class="m-card">
      <div class="m-head">
        <span class="m-dot"></span>
        <span class="m-name">${m.id}</span>
      </div>
      <div class="m-prices">
        <span class="m-p"><b>$${m.in.toFixed(2)}</b><i>вход / 1M</i></span>
        <span class="m-p"><b>$${m.out.toFixed(2)}</b><i>выход / 1M</i></span>
      </div>
      <div class="m-note">via <b>EXTANCE</b> · /v1</div>
    </div>`).join("");
})();

// ======== КОНСОЛЬ (печать → стоп на полной строке, курсор мигает) ========
const lines = [
  { type: "aq", text: "$ python /tmp/chat.py" },
  { type: "aq", text: "model: gpt-5.6 · tokens: 182 · stream: true" },
  { type: "ar", text: "Extance отвечает быстрее, чем ты читаешь это." },
  { type: "ar", text: "Один ключ — GPT, Opus, Kimi, Qwen, GLM." },
  { type: "ar", text: "Баланс тает только по факту токенов." },
  { type: "aq", text: "cost: $0.0000 · остаток: $9.99" },
];
const out = document.getElementById("consoleOut");
let li = 0, ch = 0, done = false;
function typeLine() {
  if (done) return;
  if (li >= lines.length) {
    // стоп: показываем полный вывод, курсор мигает в конце
    out.innerHTML = lines.map(l => l.text).join("\n") + '<span class="cur"></span>';
    done = true;
    return;
  }
  const html = lines.slice(0, li).map(l => `<span class="${l.type}">${l.text}</span>`).join("\n");
  const cur = lines[li];
  const prefix = cur.text.slice(0, ch).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  out.innerHTML = html + "\n" + `<span class="${cur.type}">${prefix}</span><span class="cur"></span>`;
  ch++;
  if (ch > cur.text.length) { ch = 0; li++; setTimeout(typeLine, 260); }
  else setTimeout(typeLine, 13);
}
setTimeout(typeLine, 700);

// ======== SCROLL REVEAL ========
(function scrollReveal() {
  const els = document.querySelectorAll("section.block, .final-cta, .trust-strip");
  els.forEach(el => el.classList.add("reveal"));
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add("on"); io.unobserve(e.target); } });
    }, { threshold: 0.08 });
    els.forEach(el => io.observe(el));
  } else {
    els.forEach(el => el.classList.add("on"));
  }
})();

// ======== КОПИРОВАНИЕ КОДА ========
async function copyCode() {
  const code = document.getElementById("codeBlock");
  const text = code.textContent.replace(/APP_URL/g, APP_URL || "https://api.extance.example").trim();
  try {
    await navigator.clipboard.writeText(text);
    const btn = document.querySelector(".code-panel .copy-btn");
    const old = btn.textContent;
    btn.textContent = "✓ Скопировано";
    setTimeout(() => btn.textContent = old, 1800);
  } catch (e) {
    const ta = document.createElement("textarea");
    ta.value = text; document.body.appendChild(ta); ta.select();
    document.execCommand("copy"); ta.remove();
  }
}