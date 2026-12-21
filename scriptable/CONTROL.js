const ACC = [["influenciados", "INFL"], ["redsound", "RED"], ["almaviva", "ALMA"]];
const RED = new Color("#FF2D3F"), WHITE = Color.white(), GRAY = new Color("#FFFFFF", 0.7);
const fm = FileManager.local();
const FILE = fm.joinPath(fm.documentsDirectory(), "clipeamos-control.json");
const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Madrid" }).format(new Date());
const all = fm.fileExists(FILE) ? JSON.parse(fm.readString(FILE)) : {};
const day = all[today] || {};
const slots = id => day[id] || [0, 0, 0];
const save = () => { all[today] = day; for (const k of Object.keys(all).sort().slice(0, -14)) delete all[k]; fm.writeString(FILE, JSON.stringify(all)); };
const count = f => ACC.reduce((n, [id]) => n + slots(id).filter(f).length, 0);
const ICON = ["⬜️", "🎬", "✅"], WORD = ["Pendiente", "Hecho", "Publicado"];

function widget() {
  const made = count(v => v >= 1), pub = count(v => v === 2);
  const w = new ListWidget();
  w.backgroundColor = Color.black();
  w.setPadding(14, 16, 14, 16);
  w.url = "scriptable:///run/" + encodeURIComponent(Script.name());
  const row = w.addStack(); row.centerAlignContent();
  const left = row.addStack(); left.layoutVertically();
  const l1 = left.addText("Publicados"); l1.font = Font.systemFont(13); l1.textColor = GRAY;
  const l2 = left.addText(pub + " de 9"); l2.font = Font.boldSystemFont(28); l2.textColor = WHITE;
  const l3 = left.addText(made + (made === 1 ? " hecho" : " hechos")); l3.font = Font.systemFont(13); l3.textColor = GRAY;
  left.addSpacer(6);
  const bar = left.addStack(); bar.size = new Size(96, 6); bar.cornerRadius = 3; bar.backgroundColor = new Color("#FFFFFF", 0.18);
  if (pub) { const f = bar.addStack(); f.size = new Size(Math.max(6, 96 * pub / 9), 6); f.backgroundColor = RED; f.cornerRadius = 3; bar.addSpacer(); }
  row.addSpacer();
  const grid = row.addStack(); grid.layoutVertically(); grid.spacing = 8;
  for (const [id, short] of ACC) {
    const r = grid.addStack(); r.centerAlignContent(); r.spacing = 8;
    const box = r.addStack(); box.size = new Size(44, 32); box.centerAlignContent();
    const n = box.addText(short); n.font = Font.semiboldSystemFont(15); n.textColor = WHITE;
    box.addSpacer();
    slots(id).forEach(v => {
      const c = r.addStack(); c.size = new Size(32, 32); c.cornerRadius = 8; c.centerAlignContent();
      c.backgroundColor = v === 2 ? RED : new Color("#FFFFFF", 0.08);
      c.borderWidth = v === 1 ? 3 : 1; c.borderColor = v === 0 ? new Color("#FF2D3F", 0.5) : RED;
      const sym = v === 1 ? "film" : v === 2 ? "checkmark" : null;
      if (sym) { const im = c.addImage(SFSymbol.named(sym).image); im.imageSize = new Size(16, 16); im.tintColor = v === 2 ? WHITE : RED; }
    });
  }
  return w;
}

// Pantalla con botones: cada botón cambia ese vídeo (pendiente -> hecho -> publicado -> pendiente)
function fill(table) {
  table.removeAllRows();
  const head = new UITableRow(); head.isHeader = true; head.height = 60;
  head.addText("Vídeos de hoy", count(v => v === 2) + " de 9 publicados · " + count(v => v >= 1) + " hechos");
  table.addRow(head);
  for (const [id, short] of ACC) {
    const r = new UITableRow(); r.height = 70;
    const name = r.addText(short); name.widthWeight = 25; name.titleFont = Font.boldSystemFont(18);
    slots(id).forEach((v, i) => {
      const b = r.addButton(ICON[v]); b.widthWeight = 25; b.centerAligned();
      b.onTap = () => { const s = slots(id); s[i] = (s[i] + 1) % 3; day[id] = s; save(); fill(table); table.reload(); };
    });
    table.addRow(r);
  }
  const tip = new UITableRow(); tip.height = 50;
  const t = tip.addText("Toca un vídeo para cambiarlo: ⬜️ → 🎬 hecho → ✅ publicado"); t.titleFont = Font.systemFont(13);
  table.addRow(tip);
}

if (config.runsInWidget) {
  Script.setWidget(widget());
} else {
  const table = new UITable(); table.showSeparators = true;
  fill(table);
  await table.present();
  Script.setWidget(widget());
}
Script.complete();
