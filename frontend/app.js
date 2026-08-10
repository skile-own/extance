// ======== НАСТРОЙКА ========
// Сюда впиши домен твоего бэкенда (VPS), куда будут вести кнопки "Войти/Начать".
// Пока пусто — ссылки ведут на те же относительные пути.
// Пример: const APP_URL = "https://api.extance.ru";
const APP_URL = "";

// ======== МОДЕЛИ (синхронизируй с config.json бэкенда) ========
const MODELS = [
  { id: "gpt-5.6",   price: 0.08, prov: "cun · seekai" },
  { id: "opus-5",    price: 0.10, prov: "tabitoken · cun" },
  { id: "opus-4.8",  price: 0.08, prov: "tabitoken · cun" },
  { id: "kimi-k2.6", price: 0.05, prov: "hcnsec · cun" },
  { id: "qwen-max",  price: 0.04, prov: "cun · hcnsec" },
  { id: "glm-4.6",   price: 0.04, prov: "cun · seekai" },
  { id: "fable-1",   price: 0.06, prov: "cun" },
];

// подставляем APP_URL в ссылки и код
(function applyAppUrl() {
  if (!APP_URL) return;
  document.querySelectorAll("a[href*='APP_URL']").forEach(a =>
    a.setAttribute("href", a.getAttribute("href").replaceAll("APP_URL", APP_URL))
  );
  document.querySelectorAll("pre, .kwx").forEach(el =>
    el.innerHTML = el.innerHTML.replaceAll("APP_URL", APP_URL)
  );
})();

// рендерим карточки моделей
(function renderModels() {
  const grid = document.getElementById("modelsGrid");
  grid.innerHTML = MODELS.map(m => `
    <div class="card">
      <span class="tag-model">API</span>
      <h3 class="model">${m.id}</h3>
      <div class="price">$${m.price} / 1M</div>
      <div class="prov">${m.prov}</div>
    </div>`).join("");
})();

// ======== ПОП-КОНСОЛЬ ========
const lines = [
  '<span class="aq">$ python /tmp/chat.py</span>',
  '<span class="aq">model: gpt-5.6 · tokens: 182</span>',
  '<span class="ar">Extance отвечает меньше, чем за секунду.</span>',
  '<span class="ar">Подключай любой OpenAI-совместимый код —</span>',
  '<span class="ar">и твой баланс тратится только на реальные токены.</span>',
  '<span class="aq">cost: $0.0000</span>',
];
const out = document.getElementById("consoleOut");
let li = 0, ch = 0;
function bare(html) { return html.replace(/<[^>]+>/g, ""); }
function typeLine() {
  if (li >= lines.length) { li = 0; ch = 0; setTimeout(typeLine, 3200); return; }
  const html = lines.slice(0, li).join("\n");
  const cur = lines[li];
  const b = bare(cur);
  if (ch <= b.length) {
    const prefix = b.slice(0, ch).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const indent = (cur.match(/^\s*/) || [""])[0];
    out.innerHTML = html + "\n" + indent + prefix + '<span class="cur"></span>';
    ch++;
    setTimeout(typeLine, 14);
  } else {
    out.innerHTML = html + "\n" + cur;
    ch = 0; li++;
    setTimeout(typeLine, 420);
  }
}
setTimeout(typeLine, 600);