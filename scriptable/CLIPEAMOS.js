// Variables used by Scriptable.
// icon-color: red; icon-glyph: chart-line;
// =====================================================================
//  CLIPEAMOS LIVE ANALYTICS — widget para Scriptable (iOS)
//  Visualizaciones de los vídeos PUBLICADOS HOY (hora de Madrid) en cada cuenta.
//  Los datos los lee el recolector de GitHub Actions cada hora.
// =====================================================================

// ---------- CONFIGURACION (edita solo esto) ----------
const CONFIG = {
  // Repositorio publico: el widget lee el archivo directamente, sin token.
  feedUrl: "https://raw.githubusercontent.com/marcoalmaviva2005-droid/clipeamos-live-analytics/data/public/clipeamos.json",
  useToken: false,
  keychainKey: "clipeamos.github.token", // el token NO se escribe en este archivo
  refreshMinutes: 30,                    // sugerencia a iOS; iOS decide el momento real
  staleHours: 3,                         // a partir de aqui el dato se marca como antiguo
  timeZone: "Europe/Madrid",
};

// ---------- IDENTIDAD VISUAL ----------
const COL = {
  bg: new Color("#000000"),
  ink: new Color("#FFFFFF"),
  sub: new Color("#9A9AA0"),
  faint: new Color("#2A2A2E"),
  red: new Color("#FF2D3F"),
  green: new Color("#22D468"),
  greenBg: new Color("#22D468", 0.16),
  slot: new Color("#FFFFFF", 0.07),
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
  const t = a.textFieldValue(0).replace(/\s+/g, "");
  if (t) Keychain.set(CONFIG.keychainKey, t);
  return t || null;
}

function todayKey(d = new Date()) {
  try {
    return new Intl.DateTimeFormat("en-CA", { timeZone: CONFIG.timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
  } catch (e) {
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
}

// DATOS SIMULADOS: solo se usan mientras feedUrl no esta configurada (sale la etiqueta SIMULADO).
function demoFeed() {
  const now = Date.now();
  const v = (time, views) => ({ time, views, hit: views >= 10000, gone: false });
  const acc = (id, name, handle, videos) => ({ id, name, handle, goal: 3, videos, posted: videos.length,
    views: videos.reduce((s, x) => s + x.views, 0), error: null, stale: false });
  const accounts = [
    acc("influenciados", "INFLUENCIADOS", "@_influenciados", [v("09:30", 14820), v("14:00", 6210), v("19:15", 1180)]),
    acc("redsound", "REDSOUND", "@_redsound", [v("10:00", 8930), v("16:30", 2475)]),
    acc("almaviva", "ALMAVIVA", "@_almaviva", [v("12:00", 10460)]),
  ];
  return { simulated: true, generated_at: new Date(now - 7 * 60000).toISOString(), date: todayKey(),
    milestone: 10000, accounts,
    total: { views: accounts.reduce((s, a) => s + a.views, 0), posted: 6, goal: 9, complete: true } };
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
    if (token) req.headers.Authorization = "Bearer " + token.trim();
    const data = await req.loadJSON();
    const code = req.response && req.response.statusCode;
    if (code !== 200) throw new Error("HTTP " + code + (data && data.message ? " " + data.message : ""));
    if (!data || !Array.isArray(data.accounts) || data.schema !== 2) throw new Error("Formato inesperado");
    fm.writeString(CACHE, JSON.stringify(data));
    return { data, error: null, cached: false };
  } catch (e) {
    error = String(e.message || e);
  }
  if (fm.fileExists(CACHE)) {
    const data = JSON.parse(fm.readString(CACHE));
    if (data.schema === 2) return { data, error, cached: true };
  }
  return { data: null, error, cached: true };
}

// Pasada la medianoche, hasta la siguiente lectura, el dia nuevo empieza vacio
// (nunca se muestran los videos de ayer como si fueran de hoy).
function forToday(feed) {
  if (!feed || feed.date === todayKey()) return feed;
  const accounts = feed.accounts.map((a) => Object.assign({}, a, { videos: [], posted: 0, views: 0 }));
  return Object.assign({}, feed, { accounts, newDay: true,
    total: { views: 0, posted: 0, goal: feed.total.goal, complete: false } });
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
function hhmm(iso) {
  const d = new Date(iso);
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}
function ageHours(iso) { return (Date.now() - new Date(iso).getTime()) / 3.6e6; }
function updatedLabel(feed, res) {
  if (!feed) return "sin conexión";
  if (feed.newDay) return "nuevo día · esperando lectura";
  const h = ageHours(feed.generated_at);
  if (h >= CONFIG.staleHours) return "dato de hace " + Math.floor(h) + " h";
  return "act. " + hhmm(feed.generated_at) + (res.cached ? " · caché" : "");
}
function isAlert(feed) {
  return !feed || ageHours(feed.generated_at) >= CONFIG.staleHours || feed.accounts.some((a) => a.error);
}
function totalOf(feed) { return feed ? feed.total : { views: null, posted: 0, goal: 9, complete: false }; }
// Total del dia en verde al llegar a 100.000 vistas
const TOTAL_GOAL = 100000;
function heroCol(t) { return (t.views || 0) >= TOTAL_GOAL ? COL.green : COL.ink; }
function countText(t) { return t.posted + "/" + t.goal + " vídeos"; }

// ---------- PIEZAS ----------
function txt(stack, s, font, color, opts = {}) {
  const t = stack.addText(s);
  t.font = font; t.textColor = color; t.lineLimit = opts.lines || 1;
  if (opts.scale) t.minimumScaleFactor = opts.scale;
  if (opts.right) t.rightAlignText();
  return t;
}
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
function simBadge(stack, size) {
  const b = stack.addStack();
  b.borderColor = COL.red; b.borderWidth = 1; b.cornerRadius = 3;
  b.setPadding(1, 3, 1, 3);
  txt(b, "SIMULADO", F.label(size), COL.red);
}
// Marcador de cumplimiento: un punto por video del objetivo (rojo = publicado, gris = pendiente)
function goalDots(stack, posted, goal, d) {
  const row = stack.addStack(); row.centerAlignContent();
  for (let i = 0; i < goal; i++) {
    const dot = row.addStack(); dot.size = new Size(d, d); dot.cornerRadius = d / 2;
    dot.backgroundColor = i < posted ? COL.red : COL.faint;
    if (i < goal - 1) row.addSpacer(Math.max(2, Math.round(d / 2)));
  }
  return row;
}
// Hueco de una publicacion: vacio si aun no se ha publicado; verde al llegar al hito.
function slot(stack, video, w, h, opts = {}) {
  const s = stack.addStack();
  s.size = new Size(w, h); s.cornerRadius = 5; s.layoutVertically(); s.centerAlignContent();
  s.setPadding(0, 5, 0, 5);
  if (!video) {
    s.borderColor = COL.faint; s.borderWidth = 1;
    blk(s, opts.label || "", F.small(opts.font || 10), COL.faint);
    return s;
  }
  s.backgroundColor = video.hit ? COL.greenBg : COL.slot;
  if (video.hit) { s.borderColor = COL.green; s.borderWidth = 1; }
  if (opts.time) blk(s, video.time + (video.gone ? " · borrado" : ""), F.small(8), COL.sub);
  blk(s, compact(video.views), F.num(opts.font || 11), video.hit ? COL.green : (video.gone ? COL.sub : COL.ink), { scale: 0.6 });
  return s;
}
function slots(stack, a, totalW, h, opts = {}) {
  const row = stack.addStack();
  const n = a.goal || 3, gap = 4;
  const w = Math.floor((totalW - gap * (n - 1)) / n);
  const vids = a.videos || [];
  for (let i = 0; i < n; i++) {
    let v = vids[i];
    // Si hay mas publicaciones que el objetivo, el ultimo hueco las agrupa
    if (i === n - 1 && vids.length > n) {
      const extra = vids.slice(n - 1);
      const sum = extra.reduce((s, x) => s + (x.views || 0), 0);
      v = { time: "+" + extra.length + " vídeos", views: sum, hit: extra.some((x) => x.hit), gone: false };
    }
    slot(row, v, w, h, Object.assign({ label: "" }, opts));
    if (i < n - 1) row.addSpacer(gap);
  }
  return row;
}

// ---------- TAMAÑOS ----------
function buildSmall(w, feed, res) {
  w.setPadding(14, 14, 12, 14);
  brand(w, 11);
  w.addSpacer(6);
  const lab = w.addStack(); lab.centerAlignContent();
  txt(lab, "VISTAS DE HOY", F.label(9), COL.sub);
  lab.addSpacer();
  if (feed && feed.simulated) simBadge(lab, 7);
  const t = totalOf(feed);
  blk(w, compact(t.views), F.hero(30), heroCol(t), { scale: 0.5 });
  blk(w, countText(t), F.small(9), COL.sub);
  w.addSpacer();
  (feed ? feed.accounts : []).slice(0, 3).forEach((a) => {
    const r = w.addStack(); r.centerAlignContent();
    txt(r, a.name, F.small(10), a.error ? COL.red : COL.sub, { scale: 0.7 });
    r.addSpacer(4);
    goalDots(r, a.posted, a.goal, 4);
    r.addSpacer();
    txt(r, compact(a.views), F.num(11), a.videos.some((v) => v.hit) ? COL.green : COL.ink, { right: true });
    w.addSpacer(2);
  });
  w.addSpacer(3);
  blk(w, updatedLabel(feed, res), F.small(8), isAlert(feed) ? COL.red : COL.sub);
}

function buildMedium(w, feed, res) {
  w.setPadding(14, 16, 14, 16);
  const row = w.addStack();
  const LW = 104;
  const L = row.addStack(); L.layoutVertically(); L.size = new Size(LW, 0);
  brand(L, 12);
  if (feed && feed.simulated) { L.addSpacer(4); const sb = L.addStack(); simBadge(sb, 8); sb.addSpacer(); }
  L.addSpacer();
  blk(L, "VISTAS DE HOY", F.label(9), COL.sub);
  const t = totalOf(feed);
  blk(L, compact(t.views), F.hero(32), heroCol(t), { scale: 0.45 });
  blk(L, countText(t), F.small(10), COL.sub);
  L.addSpacer();
  blk(L, updatedLabel(feed, res), F.small(9), isAlert(feed) ? COL.red : COL.sub, { scale: 0.8 });

  row.addSpacer(10);
  const sep = row.addStack(); sep.size = new Size(1, 0); sep.backgroundColor = COL.faint;
  row.addSpacer(10);

  const R = row.addStack(); R.layoutVertically();
  const RW = WIDE - 32 - LW - 21;
  const accs = feed ? feed.accounts.slice(0, 3) : [];
  if (!accs.length) blk(R, res.error || "Sin datos", F.small(11), COL.red, { lines: 3 });
  accs.forEach((a, i) => {
    const line = R.addStack(); line.centerAlignContent();
    txt(line, a.name, F.label(11), a.error ? COL.red : COL.ink, { scale: 0.7 });
    line.addSpacer(5);
    txt(line, a.posted + "/" + a.goal, F.small(9), COL.sub);
    line.addSpacer();
    txt(line, compact(a.views), F.num(12), COL.ink, { right: true });
    R.addSpacer(3);
    slots(R, a, RW, 15, { font: 9 });
    if (i < accs.length - 1) R.addSpacer();
  });
}

function buildLarge(w, feed, res) {
  w.setPadding(18, 18, 16, 18);
  const head = w.addStack(); head.centerAlignContent();
  brand(head, 15);
  if (feed && feed.simulated) simBadge(head, 9);
  else txt(head, "LIVE ANALYTICS", F.label(9), COL.sub);
  w.addSpacer(8);
  blk(w, "VISTAS DE LOS VÍDEOS PUBLICADOS HOY", F.label(10), COL.sub);
  const t = totalOf(feed);
  const hero = w.addStack(); hero.bottomAlignContent();
  txt(hero, compact(t.views), F.hero(44), heroCol(t), { scale: 0.5 });
  hero.addSpacer();
  const cnt = hero.addStack(); cnt.layoutVertically();
  blk(cnt, t.posted + "/" + t.goal, F.num(20), COL.ink, { right: true });
  blk(cnt, "vídeos", F.small(10), COL.sub, { right: true });
  w.addSpacer(10);
  const inner = WIDE - 36;
  const accs = feed ? feed.accounts.slice(0, 3) : [];
  if (!accs.length) blk(w, res.error || "Sin datos", F.small(12), COL.red, { lines: 3 });
  accs.forEach((a, i) => {
    const line = w.addStack(); line.centerAlignContent();
    const names = line.addStack(); names.layoutVertically();
    blk(names, a.name, F.label(14), a.error ? COL.red : COL.ink);
    blk(names, a.error ? a.error : a.handle || "", F.small(10), a.error ? COL.red : COL.sub);
    line.addSpacer();
    const nums = line.addStack(); nums.layoutVertically(); nums.size = new Size(84, 0);
    blk(nums, compact(a.views), F.num(18), COL.ink, { right: true });
    const g = nums.addStack(); g.addSpacer(); goalDots(g, a.posted, a.goal, 5);
    w.addSpacer(5);
    slots(w, a, inner, 30, { time: true, font: 12, label: "pendiente" });
    if (i < accs.length - 1) w.addSpacer(9);
  });
  w.addSpacer();
  const foot = w.addStack(); foot.centerAlignContent();
  txt(foot, updatedLabel(feed, res), F.small(9), isAlert(feed) ? COL.red : COL.sub);
  foot.addSpacer();
  const dot = foot.addStack(); dot.size = new Size(6, 6); dot.cornerRadius = 3; dot.backgroundColor = COL.green;
  foot.addSpacer(4);
  txt(foot, compact((feed && feed.milestone) || 10000) + " vistas", F.small(9), COL.sub);
}

function buildAccessory(w, feed, family) {
  const t = totalOf(feed);
  if (family === "accessoryInline") {
    txt(w, "CLIPEAMOS " + compact(t.views) + " · " + t.posted + "/" + t.goal, F.label(12), COL.ink);
  } else if (family === "accessoryCircular") {
    w.addSpacer();
    txt(w, t.posted + "/" + t.goal, F.label(9), COL.ink).centerAlignText();
    txt(w, compact(t.views).replace(" ", ""), F.hero(13), COL.ink, { scale: 0.5 }).centerAlignText();
    w.addSpacer();
  } else {
    blk(w, "CLIPEAMOS · HOY", F.brand(11), COL.ink);
    blk(w, compact(t.views), F.hero(22), COL.ink, { scale: 0.6 });
    blk(w, countText(t) + (feed ? " · " + hhmm(feed.generated_at) : ""), F.small(10), COL.ink);
  }
}

// Diagnostico de conexion (no muestra el token, solo su forma)
async function diagnose() {
  const lines = [];
  const t = Keychain.contains(CONFIG.keychainKey) ? Keychain.get(CONFIG.keychainKey) : "";
  lines.push("Token guardado: " + (t ? "sí" : "NO"));
  if (t) {
    lines.push("Longitud: " + t.length + " (lo normal: 93)");
    lines.push("Empieza por github_pat_: " + (t.startsWith("github_pat_") ? "sí" : "NO"));
    lines.push("Espacios o saltos de línea: " + (/\s/.test(t) ? "SÍ (mal)" : "no"));
  }
  const repo = CONFIG.feedUrl.split("/contents/")[0];
  for (const [label, url] of [["Token válido (GitHub)", "https://api.github.com/rate_limit"], ["Acceso al repositorio", repo], ["Archivo de datos", CONFIG.feedUrl]]) {
    try {
      const r = new Request(url);
      r.headers = { Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" };
      if (t) r.headers.Authorization = "Bearer " + t.trim();
      await r.loadString();
      lines.push(label + ": HTTP " + r.response.statusCode);
    } catch (e) { lines.push(label + ": error " + e); }
  }
  if (t) {
    try {
      const r = new Request("https://api.github.com/user");
      r.headers = { Accept: "application/vnd.github+json", Authorization: "Bearer " + t.trim() };
      const u = await r.loadJSON();
      lines.push("Cuenta del token: " + (u.login || "HTTP " + r.response.statusCode));
    } catch (e) { lines.push("Cuenta del token: error " + e); }
    lines.push("Termina en: …" + t.trim().slice(-4));
  }
  const a = new Alert();
  a.title = "Diagnóstico CLIPEAMOS";
  a.message = lines.join("\n");
  a.addAction("OK");
  await a.present();
}

// ---------- PRINCIPAL ----------
async function run() {
  let family = config.widgetFamily;
  if (config.runsInApp) {
    const m = new Alert();
    m.title = "CLIPEAMOS";
    const opts = ["Vista previa pequeño", "Vista previa mediano", "Vista previa grande"];
    if (CONFIG.useToken) opts.push("Cambiar token de GitHub", "Diagnóstico");
    opts.forEach((x) => m.addAction(x));
    m.addCancelAction("Cerrar");
    const c = await m.present();
    if (c === -1) return Script.complete();
    if (c === 4) { await diagnose(); return Script.complete(); }
    if (c === 3) {
      if (Keychain.contains(CONFIG.keychainKey)) Keychain.remove(CONFIG.keychainKey);
      await getToken();
      family = "medium";
    } else family = ["small", "medium", "large"][c];
  }
  family = family || "medium";
  const res = await loadFeed();
  const feed = forToday(res.data);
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
