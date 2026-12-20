// Variables used by Scriptable.
// icon-color: red; icon-glyph: chart-line;
// =====================================================================
//  CLIPEAMOS LIVE ANALYTICS — widget para Scriptable (iOS)
//  Muestra las visualizaciones de las ultimas 24 h de cada cuenta.
//  Los datos los calcula el recolector de GitHub Actions cada hora.
// =====================================================================

// ---------- CONFIGURACION (edita solo esto) ----------
const CONFIG = {
  // Repositorio privado: URL de la API de GitHub (necesita token en el Llavero).
  // Repositorio publico: puedes usar la URL raw.githubusercontent.com y poner useToken:false.
  feedUrl: "https://api.github.com/repos/TU_USUARIO/clipeamos-live-analytics/contents/public/clipeamos.json?ref=main",
  useToken: true,
  keychainKey: "clipeamos.github.token", // el token NO se escribe en este archivo
  refreshMinutes: 30,                    // sugerencia a iOS; iOS decide el momento real
  staleHours: 3,                         // a partir de aqui el dato se marca como antiguo
};

// ---------- IDENTIDAD VISUAL ----------
const COL = {
  bg: new Color("#000000"),
  ink: new Color("#FFFFFF"),
  sub: new Color("#9A9AA0"),
  faint: new Color("#2A2A2E"),
  red: new Color("#FF2D3F"),
};
const F = {
  brand: (s) => Font.heavySystemFont(s),
  hero: (s) => Font.heavyRoundedSystemFont(s),
  num: (s) => Font.boldRoundedSystemFont(s),
  label: (s) => Font.semiboldSystemFont(s),
  small: (s) => Font.mediumSystemFont(s),
};

// Ancho aproximado del widget mediano/grande segun el iPhone (iOS no lo expone a Scriptable)
const SW = Device.screenSize().width;
const WIDE = SW >= 428 ? 364 : SW >= 390 ? 338 : 321;

// ---------- DATOS ----------
const fm = FileManager.local();
const CACHE = fm.joinPath(fm.documentsDirectory(), "clipeamos-cache.json");

async function getToken() {
  if (!CONFIG.useToken) return null;
  if (Keychain.contains(CONFIG.keychainKey)) return Keychain.get(CONFIG.keychainKey);
  if (!config.runsInApp) return null;
  const a = new Alert();
  a.title = "Token de GitHub";
  a.message = "Pega el token de solo lectura (fine-grained, permiso Contents: Read). Se guarda en el Llavero de iOS.";
  a.addSecureTextField("github_pat_...");
  a.addAction("Guardar");
  a.addCancelAction("Cancelar");
  if ((await a.present()) === -1) return null;
  const t = a.textFieldValue(0).trim();
  if (t) Keychain.set(CONFIG.keychainKey, t);
  return t || null;
}

// DATOS SIMULADOS: solo se usan mientras feedUrl no esta configurada (sale la etiqueta SIMULADO).
function demoFeed() {
  const now = Date.now();
  const series = Array.from({ length: 24 }, (_, i) => {
    const h = new Date(now - (23 - i) * 3.6e6).getHours();
    return { t: new Date(now - (23 - i) * 3.6e6).toISOString(),
      views: Math.round(9000 + 21000 * Math.max(0, 1 - Math.abs(h - 21) / 12)) };
  });
  const acc = (id, name, handle, views, quality) => ({ id, name, handle, views, quality,
    window_minutes: 1439, error: null, notes: [] });
  return { simulated: true, generated_at: new Date(now - 7 * 60000).toISOString(),
    total: { views: 516691, quality: "aprox", accounts_counted: 3, accounts_total: 3 },
    accounts: [acc("c1", "CLIPEAMOS", "@cuenta1", 325211, "exacta"),
      acc("c2", "CUENTA 2", "@cuenta2", 135631, "aprox"),
      acc("c3", "CUENTA 3", "@cuenta3", 55849, "exacta")], series };
}

async function loadFeed() {
  if (CONFIG.feedUrl.includes("TU_USUARIO")) return { data: demoFeed(), error: null, cached: false };
  let error = null;
  try {
    const req = new Request(CONFIG.feedUrl);
    req.timeoutInterval = 15;
    req.headers = { Accept: "application/vnd.github.raw+json", "X-GitHub-Api-Version": "2022-11-28" };
    const token = await getToken();
    if (CONFIG.useToken && !token) throw new Error("Falta el token de GitHub");
    if (token) req.headers.Authorization = "Bearer " + token;
    const data = await req.loadJSON();
    const code = req.response && req.response.statusCode;
    if (code !== 200) throw new Error("HTTP " + code + (data && data.message ? " " + data.message : ""));
    if (!data || !Array.isArray(data.accounts)) throw new Error("Formato inesperado");
    fm.writeString(CACHE, JSON.stringify(data));
    return { data, error: null, cached: false };
  } catch (e) {
    error = String(e.message || e);
  }
  if (fm.fileExists(CACHE)) {
    return { data: JSON.parse(fm.readString(CACHE)), error, cached: true };
  }
  return { data: null, error, cached: true };
}

// ---------- FORMATO ----------
function group(n) {
  return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}
function compact(n) {
  if (n === null || n === undefined) return "—";
  const a = Math.abs(n);
  const dec = (x, d) => x.toFixed(d).replace(".", ",").replace(/,0+$/, "");
  if (a >= 1e6) return dec(n / 1e6, a >= 1e8 ? 0 : a >= 1e7 ? 1 : 2) + " M";
  if (a >= 1e4) return dec(n / 1e3, a >= 1e5 ? 0 : 1) + " K";
  return group(n);
}
function mark(q) { return q === "exacta" ? "" : (q === "sin_datos" ? "" : "≈"); }
function valueText(views, q) { return views === null || views === undefined ? "—" : mark(q) + compact(views); }
function hhmm(iso) {
  const d = new Date(iso);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}
function ageHours(iso) { return (Date.now() - new Date(iso).getTime()) / 3.6e6; }
function updatedLabel(feed, res) {
  if (!feed) return "sin conexión";
  const h = ageHours(feed.generated_at);
  if (h >= CONFIG.staleHours) return "dato de hace " + Math.floor(h) + " h";
  return "act. " + hhmm(feed.generated_at) + (res.cached ? " · caché" : "");
}
function isAlert(feed, res) {
  return !feed || ageHours(feed.generated_at) >= CONFIG.staleHours ||
    feed.accounts.some((a) => a.error);
}
// Con mas cuentas de las que caben, se muestran las de mas vistas (el total las incluye todas).
function topAccounts(feed, k) {
  if (!feed) return [];
  if (feed.accounts.length <= k) return feed.accounts;
  return [...feed.accounts].sort((a, b) => (b.views || 0) - (a.views || 0)).slice(0, k);
}
function qualityLabel(q) {
  return { exacta: "", aprox: "aprox.", parcial: "parcial", sin_datos: "acumulando" }[q] || "";
}

// ---------- PIEZAS ----------
function txt(stack, s, font, color, opts = {}) {
  const t = stack.addText(s);
  t.font = font; t.textColor = color; t.lineLimit = opts.lines || 1;
  if (opts.scale) t.minimumScaleFactor = opts.scale;
  if (opts.right) t.rightAlignText();
  return t;
}
// Linea de texto alineada a la izquierda (o derecha) dentro de una pila vertical.
function blk(parent, s, font, color, opts = {}) {
  const h = parent.addStack();
  if (opts.right) h.addSpacer();
  const t = txt(h, s, font, color, opts);
  if (!opts.right) h.addSpacer();
  return t;
}
function brand(stack, size) {
  const row = stack.addStack();
  row.centerAlignContent();
  const bar = row.addStack();
  bar.size = new Size(Math.round(size * 0.32), Math.round(size * 1.05));
  bar.backgroundColor = COL.red; bar.cornerRadius = 1.5;
  row.addSpacer(Math.round(size * 0.4));
  txt(row, "CLIPEAMOS", F.brand(size), COL.ink);
  row.addSpacer();
  return row;
}
// Etiqueta visible cuando los datos son simulados (nunca se confunden con reales).
function simBadge(stack, size) {
  const b = stack.addStack();
  b.borderColor = COL.red; b.borderWidth = 1; b.cornerRadius = 3;
  b.setPadding(1, 3, 1, 3);
  txt(b, "SIMULADO", F.label(size), COL.red);
}
function shareBar(stack, width, share) {
  const track = stack.addStack();
  track.size = new Size(width, 3);
  track.backgroundColor = COL.faint; track.cornerRadius = 1.5;
  const w = Math.max(0, Math.min(width, Math.round(width * share)));
  if (w > 0) {
    const fill = track.addStack();
    fill.size = new Size(w, 3); fill.backgroundColor = COL.red; fill.cornerRadius = 1.5;
  }
  track.addSpacer();
}
function sparkline(series, w, h) {
  const ctx = new DrawContext();
  ctx.size = new Size(w, h); ctx.opaque = false; ctx.respectScreenScale = true;
  const vals = series.map((p) => p.views);
  const max = Math.max(1, ...vals.filter((v) => v !== null));
  const n = vals.length, gap = 2, bw = (w - gap * (n - 1)) / n;
  vals.forEach((v, i) => {
    const x = i * (bw + gap);
    if (v === null) {
      ctx.setFillColor(COL.faint);
      ctx.fillRect(new Rect(x, h - 2, bw, 2));
      return;
    }
    const bh = Math.max(2, (v / max) * h);
    ctx.setFillColor(i === n - 1 ? COL.red : new Color("#FF2D3F", 0.55));
    const p = new Path();
    p.addRoundedRect(new Rect(x, h - bh, bw, bh), 1.5, 1.5);
    ctx.addPath(p); ctx.fillPath();
  });
  return ctx.getImage();
}

// ---------- TAMAÑOS ----------
function buildSmall(w, feed, res) {
  w.setPadding(14, 14, 12, 14);
  brand(w, 11);
  w.addSpacer(6);
  const lab = w.addStack(); lab.centerAlignContent();
  txt(lab, "VISTAS · 24 H", F.label(9), COL.sub);
  lab.addSpacer();
  if (feed && feed.simulated) simBadge(lab, 7);
  const total = feed ? feed.total : { views: null, quality: "sin_datos" };
  blk(w, valueText(total.views, total.quality), F.hero(30), COL.ink, { scale: 0.5 });
  w.addSpacer();
  const accs = topAccounts(feed, 3);
  accs.forEach((a) => {
    const r = w.addStack(); r.centerAlignContent();
    const dot = r.addStack(); dot.size = new Size(3, 9); dot.backgroundColor = a.error ? COL.red : COL.faint;
    r.addSpacer(4);
    txt(r, a.name, F.small(10), COL.sub);
    r.addSpacer();
    txt(r, valueText(a.views, a.quality), F.num(11), COL.ink, { right: true });
    w.addSpacer(2);
  });
  w.addSpacer(4);
  blk(w, updatedLabel(feed, res), F.small(8), isAlert(feed, res) ? COL.red : COL.sub);
}

function buildMedium(w, feed, res) {
  w.setPadding(14, 16, 14, 16);
  const row = w.addStack();
  // Columna izquierda: marca + total
  const L = row.addStack(); L.layoutVertically(); L.size = new Size(120, 0);
  brand(L, 12);
  if (feed && feed.simulated) { L.addSpacer(4); const sb = L.addStack(); simBadge(sb, 8); sb.addSpacer(); }
  L.addSpacer();
  blk(L, "VISTAS · 24 H", F.label(9), COL.sub);
  const total = feed ? feed.total : { views: null, quality: "sin_datos" };
  blk(L, valueText(total.views, total.quality), F.hero(36), COL.ink, { scale: 0.45 });
  const q = qualityLabel(total.quality);
  blk(L, q ? q : "total " + (feed ? feed.total.accounts_counted : 0) + " cuentas", F.small(9), q ? COL.red : COL.sub);
  L.addSpacer();
  blk(L, updatedLabel(feed, res), F.small(9), isAlert(feed, res) ? COL.red : COL.sub);

  row.addSpacer(12);
  const sep = row.addStack(); sep.size = new Size(1, 0); sep.backgroundColor = COL.faint;
  row.addSpacer(12);

  // Columna derecha: cuentas
  const R = row.addStack(); R.layoutVertically();
  const accs = topAccounts(feed, 3);
  const max = Math.max(1, ...accs.map((a) => a.views || 0));
  const barW = WIDE - 32 - 120 - 25 - 4;
  R.addSpacer();
  accs.forEach((a, i) => {
    const line = R.addStack(); line.centerAlignContent();
    txt(line, a.name, F.label(13), COL.ink, { scale: 0.8 });
    if (a.error) { line.addSpacer(3); txt(line, "!", F.brand(12), COL.red); }
    line.addSpacer();
    txt(line, valueText(a.views, a.quality), F.num(15), COL.ink, { right: true });
    R.addSpacer(4);
    shareBar(R, barW, (a.views || 0) / max);
    if (i < accs.length - 1) R.addSpacer();
  });
  if (!accs.length) blk(R, res.error || "Sin datos", F.small(11), COL.red, { lines: 3 });
  R.addSpacer();
}

function buildLarge(w, feed, res) {
  w.setPadding(18, 18, 16, 18);
  const head = w.addStack(); head.centerAlignContent();
  brand(head, 15);
  if (feed && feed.simulated) simBadge(head, 9);
  else txt(head, "LIVE ANALYTICS", F.label(9), COL.sub);
  w.addSpacer(8);
  blk(w, "VISTAS EN LAS ÚLTIMAS 24 H", F.label(10), COL.sub);
  const total = feed ? feed.total : { views: null, quality: "sin_datos" };
  blk(w, valueText(total.views, total.quality), F.hero(46), COL.ink, { scale: 0.5 });
  const q = qualityLabel(total.quality);
  blk(w, (total.views !== null ? group(total.views) + " visualizaciones" : "Esperando datos") + (q ? " · " + q : ""),
    F.small(11), q ? COL.red : COL.sub);
  const n = feed ? feed.accounts.length : 0;
  const inner = WIDE - 36;
  if (feed && feed.series && n <= 3) {
    w.addSpacer(8);
    const img = w.addImage(sparkline(feed.series, inner, 34));
    img.imageSize = new Size(inner, 34);
    const ax = w.addStack();
    txt(ax, "hace 24 h", F.small(8), COL.sub); ax.addSpacer(); txt(ax, "vistas por hora", F.small(8), COL.sub);
    ax.addSpacer(); txt(ax, "ahora", F.small(8), COL.sub);
  }
  w.addSpacer(8);
  const accs = topAccounts(feed, n <= 3 ? 3 : 4);
  const max = Math.max(1, ...accs.map((a) => a.views || 0));
  const sum = Math.max(1, total.views || 0);
  accs.forEach((a) => {
    const line = w.addStack(); line.centerAlignContent();
    const names = line.addStack(); names.layoutVertically();
    blk(names, a.name + (a.error ? "  !" : ""), F.label(14), a.error ? COL.red : COL.ink);
    blk(names, a.error ? a.error : (a.handle || "") + (qualityLabel(a.quality) ? " · " + qualityLabel(a.quality) : ""),
      F.small(10), a.error ? COL.red : COL.sub);
    line.addSpacer();
    const nums = line.addStack(); nums.layoutVertically();
    blk(nums, valueText(a.views, a.quality), F.num(18), COL.ink, { right: true });
    blk(nums, a.views !== null ? Math.round((a.views / sum) * 100) + " %" : "", F.small(10), COL.sub, { right: true });
    w.addSpacer(3);
    shareBar(w, inner, (a.views || 0) / max);
    w.addSpacer(6);
  });
  w.addSpacer();
  const foot = w.addStack();
  const win = feed && feed.accounts[0] && feed.accounts[0].window_minutes;
  txt(foot, updatedLabel(feed, res), F.small(9), isAlert(feed, res) ? COL.red : COL.sub);
  foot.addSpacer();
  if (win) txt(foot, "ventana " + Math.floor(win / 60) + " h " + (win % 60) + " min", F.small(9), COL.sub);
}

function buildAccessory(w, feed, family) {
  const total = feed ? feed.total : { views: null, quality: "sin_datos" };
  if (family === "accessoryInline") {
    txt(w, "CLIPEAMOS " + valueText(total.views, total.quality) + " · 24 h", F.label(12), COL.ink);
  } else if (family === "accessoryCircular") {
    w.addSpacer();
    txt(w, "24H", F.label(8), COL.ink).centerAlignText();
    txt(w, valueText(total.views, total.quality).replace(" ", ""), F.hero(13), COL.ink, { scale: 0.5 }).centerAlignText();
    w.addSpacer();
  } else {
    blk(w, "CLIPEAMOS · 24 H", F.brand(11), COL.ink);
    blk(w, valueText(total.views, total.quality), F.hero(22), COL.ink, { scale: 0.6 });
    blk(w, feed ? "act. " + hhmm(feed.generated_at) : "sin datos", F.small(10), COL.ink);
  }
}

// ---------- PRINCIPAL ----------
async function run() {
  let family = config.widgetFamily;
  if (config.runsInApp) {
    const m = new Alert();
    m.title = "CLIPEAMOS";
    ["Vista previa pequeño", "Vista previa mediano", "Vista previa grande", "Cambiar token de GitHub"].forEach((x) => m.addAction(x));
    m.addCancelAction("Cerrar");
    const c = await m.present();
    if (c === -1) return Script.complete();
    if (c === 3) {
      if (Keychain.contains(CONFIG.keychainKey)) Keychain.remove(CONFIG.keychainKey);
      await getToken();
      family = "medium";
    } else family = ["small", "medium", "large"][c];
  }
  family = family || "medium";
  const res = await loadFeed();
  const feed = res.data;
  const w = new ListWidget();
  w.backgroundColor = COL.bg;
  w.refreshAfterDate = new Date(Date.now() + CONFIG.refreshMinutes * 60000);
  if (family.startsWith("accessory")) buildAccessory(w, feed, family);
  else if (family === "small") buildSmall(w, feed, res);
  else if (family === "large" || family === "extraLarge") buildLarge(w, feed, res);
  else buildMedium(w, feed, res);

  if (config.runsInWidget) Script.setWidget(w);
  else if (family === "small") await w.presentSmall();
  else if (family === "large") await w.presentLarge();
  else await w.presentMedium();
  Script.complete();
}

await run();
