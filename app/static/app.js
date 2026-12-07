/* Meal Planner front end — plain JS, no build step. */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const view = $("#view");

const S = { status: null, prefs: null, weekStart: null, swapFrom: null, recipes: null };

/* ---------------------------------------------------------------- api */
async function api(method, path, body) {
  const res = await fetch("/api" + path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch { /* empty */ }
  if (res.status === 401 && !path.startsWith("/auth/") && S.user) { showLogin("You've been signed out. Sign in again to carry on."); throw new Error("Please sign in."); }
  if (!res.ok) throw new Error((data && (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail))) || res.statusText);
  return data;
}
const GET = (p) => api("GET", p);
const POST = (p, b) => api("POST", p, b || {});
const PATCH = (p, b) => api("PATCH", p, b);
const PUT = (p, b) => api("PUT", p, b);
const DEL = (p) => api("DELETE", p);


/* ---------------------------------------------------------------- icons */
const ICON = {
  calendar: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  book: '<path d="M2 4h7a3 3 0 0 1 3 3v14a2 2 0 0 0-2-2H2zM22 4h-7a3 3 0 0 0-3 3v14a2 2 0 0 1 2-2h8z"/>',
  cart: '<circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M2 3h3l2.7 12.4a2 2 0 0 0 2 1.6h8.6a2 2 0 0 0 2-1.6L22 7H6"/>',
  sliders: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
  sparkle: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 15l.7 1.8 1.8.7-1.8.7L19 20l-.7-1.8-1.8-.7 1.8-.7z"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  lock: '<rect x="4.5" y="10.5" width="15" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
  left: '<path d="M15 18l-6-6 6-6"/>',
  right: '<path d="M9 18l6-6-6-6"/>',
  down: '<path d="M6 9l6 6 6-6"/>',
  dots: '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
  swap: '<path d="M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M14 6l4 4"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>',
  check: '<path d="M5 12l5 5L20 7"/>',
  heart: '<path d="M12 20s-7-4.4-9-9a4.8 4.8 0 0 1 9-3 4.8 4.8 0 0 1 9 3c-2 4.6-9 9-9 9z"/>',
  star: '<path d="M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4 6.1 20.5l1.2-6.5L2.5 9.4l6.6-.9z"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4-6"/>',
  link: '<path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/>',
  download: '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>',
  share: '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="M8.2 10.8l7.6-4.4M8.2 13.2l7.6 4.4"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  undo: '<path d="M9 14L4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
  ban: '<circle cx="12" cy="12" r="9"/><path d="M6 6l12 12"/>',
  pot: '<path d="M3 11h18M5 11v6a3 3 0 0 0 3 3h8a3 3 0 0 0 3-3v-6M8 7c0-1 1-1 1-2M12 7c0-1 1-1 1-2M16 7c0-1 1-1 1-2"/>',
};
const ic = (n, cls = "") => `<svg class="ic ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICON[n]}</svg>`;
const THUMB_COLOURS = ["#2b6a4a", "#d8402a", "#2a6f8f", "#b5651d", "#7a8b2a", "#9b3d5a", "#3d5a80"];
function thumbStyle(title) {
  let h = 0; for (const c of title || "") h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return `background-color:${THUMB_COLOURS[h % THUMB_COLOURS.length]}`;
}
const initial = (t) => esc((t || "?").trim().charAt(0).toUpperCase());
/* recipe picture, or a coloured tile with its first letter */
const picStyle = (r) => (r.image_url ? `background-image:url('${esc(r.image_url)}')` : thumbStyle(r.title));
const picText = (r) => (r.image_url ? "" : initial(r.title));

function askConfirm(msg, yes = "Remove") {
  return new Promise((resolve) => {
    openSheet(`<h2>${esc(msg)}</h2><div class="row" style="margin-top:18px"><button class="btn primary" id="cfYes">${esc(yes)}</button><button class="btn" id="cfNo">Cancel</button></div>`, (root) => {
      $("#cfYes", root).onclick = () => { S.confirmResolve = null; closeSheet(); resolve(true); };
      $("#cfNo", root).onclick = () => closeSheet();
    });
    S.confirmResolve = resolve;
  });
}

/* ---------------------------------------------------------------- dates */
const pad = (n) => String(n).padStart(2, "0");
const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const parse = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
const addDays = (s, n) => { const d = parse(s); d.setDate(d.getDate() + n); return iso(d); };
const todayIso = () => iso(new Date());
const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const DOW_LONG = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const fmtDay = (s) => { const d = parse(s); return `${DOW[d.getDay()]} ${d.getDate()} ${MON[d.getMonth()]}`; };
function weekStartOf(s) {
  const d = parse(s);
  const startDow = (S.prefs?.week_start || "monday") === "sunday" ? 0 : 1;
  const diff = (d.getDay() - startDow + 7) % 7;
  d.setDate(d.getDate() - diff);
  return iso(d);
}
const MEAL_LABEL = { breakfast: "Breakfast", lunch: "Lunch", dinner: "Dinner" };
const mealsOn = () => (S.prefs?.meals?.length ? S.prefs.meals : ["dinner"]);
const ORDERED_MEALS = ["breakfast", "lunch", "dinner"];

/* ---------------------------------------------------------------- ui bits */
let toastTimer;
function toast(msg, ms = 2600, err = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.toggle("err", err);
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), ms);
}
function fail(e) { console.error(e); toast(e.message || String(e), 5000, true); }

function openSheet(html, onOpen) {
  $("#sheet").innerHTML = `<button class="btn ghost icon sheet-x" data-close aria-label="Close">${ic("x")}</button>` + html;
  $("#sheetWrap").hidden = false;
  document.body.style.overflow = "hidden";
  onOpen && onOpen($("#sheet"));
  const f = $("#sheet [autofocus]");
  if (f && matchMedia("(pointer:fine)").matches) f.focus();
}
function closeSheet() {
  if (S.confirmResolve) { const r = S.confirmResolve; S.confirmResolve = null; r(false); }
  $("#sheetWrap").hidden = true;
  $("#sheet").innerHTML = "";
  document.body.style.overflow = "";
}
$("#sheetWrap").addEventListener("click", (e) => { if (e.target.closest("[data-close]")) closeSheet(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeSheet(); cancelSwap(); } });

async function busy(btn, fn, label) {
  const old = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span> ${label || ""}`;
  try { return await fn(); } finally { if (btn.isConnected) { btn.disabled = false; btn.innerHTML = old; } }
}

function stars(n, name = "rating") {
  return `<span class="stars" data-stars="${name}">${[1, 2, 3, 4, 5].map((i) => `<button type="button" data-v="${i}" class="${i <= (n || 0) ? "on" : ""}" aria-label="${i} star">${ic("star", "fill")}</button>`).join("")}</span>`;
}
const roStars = (n) => (n ? `<span class="stars ro" aria-label="${n} stars">${ic("star", "fill").repeat(n)}</span>` : "");
function bindStars(root, cb) {
  $$("[data-stars]", root).forEach((el) => el.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    const v = Number(b.dataset.v);
    $$("button", el).forEach((x) => x.classList.toggle("on", Number(x.dataset.v) <= v));
    cb(v, el.dataset.stars);
  }));
}
const favLabel = (on) => `${ic("heart", on ? "fill" : "")} ${on ? "Favourite" : "Add to favourites"}`;
const mins = (m) => (m ? (m >= 60 ? `${Math.floor(m / 60)}h${m % 60 ? " " + (m % 60) + "m" : ""}` : `${m} min`) : "");
const ago = (s) => {
  if (!s) return "";
  const days = Math.round((parse(todayIso()) - parse(s)) / 864e5);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 14) return `${days} days ago`;
  if (days < 60) return `${Math.round(days / 7)} weeks ago`;
  return `${Math.round(days / 30)} months ago`;
};

const AISLES = ["Fruit & Veg", "Meat & Seafood", "Dairy & Eggs", "Bakery", "Pantry", "Herbs & Spices", "Frozen", "Drinks", "Household", "Other"];

/* scale "1 1/2 cups flour" by a factor, for display only */
const UF = { "½": .5, "⅓": 1 / 3, "⅔": 2 / 3, "¼": .25, "¾": .75, "⅛": .125, "⅜": .375, "⅝": .625, "⅞": .875 };
function fmtNum(q) {
  if (Math.abs(q - Math.round(q)) < 0.02) return String(Math.round(q));
  const w = Math.floor(q), f = q - w;
  const fr = [[.25, "¼"], [1 / 3, "⅓"], [.5, "½"], [2 / 3, "⅔"], [.75, "¾"], [.125, "⅛"]].find(([v]) => Math.abs(v - f) < 0.03);
  if (fr && q < 20) return (w || "") + fr[1];
  return q < 10 ? q.toFixed(1).replace(/\.0$/, "") : String(Math.round(q));
}
function scaleLine(line, factor) {
  if (factor === 1) return line;
  const re = /^(\s*)(\d+(?:\.\d+)?(?:\s+\d+\/\d+)?|\d+\/\d+|[½⅓⅔¼¾⅛⅜⅝⅞]|\d+\s*[½⅓⅔¼¾⅛⅜⅝⅞])/;
  const m = line.match(re);
  if (!m) return line;
  let s = m[2].trim(), v = 0;
  const uf = s.match(/[½⅓⅔¼¾⅛⅜⅝⅞]/);
  if (uf) { v = UF[uf[0]] + (parseFloat(s) || 0); }
  else if (s.includes("/")) { const parts = s.split(/\s+/); v = parts.length === 2 ? Number(parts[0]) + eval(parts[1]) : eval(parts[0]); } // eslint-disable-line no-eval
  else v = parseFloat(s);
  if (!v) return line;
  return m[1] + fmtNum(v * factor) + line.slice(m[0].length);
}

/* ---------------------------------------------------------------- units: show amounts in metric or imperial
   Recipes are kept as written; this only changes what's displayed. Cups, tsp and tbsp are left alone. */
const NUMRE = String.raw`(?:\d+(?:[.,]\d+)?(?:\s+\d+\/\d+|\s*[½⅓⅔¼¾⅛⅜⅝⅞])?|\d+\/\d+|[½⅓⅔¼¾⅛⅜⅝⅞])`;
const UNIT_DEFS = [
  // [kind, system, factor to base (g, ml, °C handled apart, cm), pattern]
  ["mass", "metric", 1000, String.raw`kg|kgs|kilo(?:gram)?s?`],
  ["mass", "metric", 1, String.raw`g|gr|grams?|grammes?`],
  ["mass", "imperial", 453.592, String.raw`lbs?|pounds?`],
  ["vol", "imperial", 29.5735, String.raw`fl\.?\s*oz|fluid\s+ounces?`],
  ["mass", "imperial", 28.3495, String.raw`oz|ounces?`],
  ["vol", "metric", 1000, String.raw`l|L|lt|litres?|liters?`],
  ["vol", "metric", 1, String.raw`ml|mL|millilit(?:re|er)s?`],
  ["vol", "imperial", 473.176, String.raw`pints?|pt`],
  ["vol", "imperial", 946.353, String.raw`quarts?|qt`],
  ["vol", "imperial", 3785.41, String.raw`gallons?|gal`],
  ["vol", "neutral", 0, String.raw`cups?|tsp|teaspoons?|tbsp|tbs|tablespoons?`],
  ["len", "metric", 1, String.raw`cm|centimet(?:re|er)s?`],
  ["len", "metric", 0.1, String.raw`mm|millimet(?:re|er)s?`],
  ["len", "imperial", 2.54, String.raw`inch(?:es)?|″|"`],
  ["temp", "metric", 0, String.raw`(?:°|º|˚)\s*C(?:elsius)?|degrees?\s*(?:C|Celsius|centigrade)|C`],
  ["temp", "imperial", 0, String.raw`(?:°|º|˚)\s*F(?:ahrenheit)?|degrees?\s*(?:F|Fahrenheit)|F`],
];
const QTY_RE = new RegExp(
  String.raw`(?<![\w.]|\d\/)(${NUMRE}(?:\s*(?:-|–|to)\s*${NUMRE}|(?:\s*[x×]\s*${NUMRE}){1,2})?)(\s*-?\s*)(` +
  UNIT_DEFS.map(([, , , p]) => `(?:${p})`).join("|") + String.raw`)(?![A-Za-z])`, "g");
const UNIT_RES = UNIT_DEFS.map(([k, s, f, p]) => [k, s, f, new RegExp(`^(?:${p})$`, p.includes("L") ? "" : "i")]);

function numVal(s) {
  s = s.trim().replace(",", ".");
  const uf = s.match(/[½⅓⅔¼¾⅛⅜⅝⅞]/);
  if (uf) return UF[uf[0]] + (parseFloat(s) || 0);
  const m = s.match(/^(\d+)\s+(\d+)\/(\d+)$/);
  if (m) return +m[1] + m[2] / m[3];
  const f = s.match(/^(\d+)\/(\d+)$/);
  if (f) return f[2] > 0 ? f[1] / f[2] : NaN;
  return parseFloat(s);
}
const roundTo = (v, step) => Math.round(v / step) * step;
function metricOut(kind, base) {
  if (kind === "mass") {
    if (base >= 1000) return `${String(Math.round(base / 100) / 10).replace(/\.0$/, "")} kg`;
    return `${base < 20 ? Math.round(base) : base < 100 ? roundTo(base, 5) : base < 500 ? roundTo(base, 10) : roundTo(base, 25)} g`;
  }
  if (kind === "vol") {
    if (base >= 1000) return `${String(Math.round(base / 100) / 10).replace(/\.0$/, "")} L`;
    return `${base < 20 ? Math.round(base) : base < 100 ? roundTo(base, 5) : roundTo(base, 10)} ml`;
  }
  if (kind === "len") return base < 2 ? `${fmtNum(roundTo(base, 0.5))} cm` : `${Math.round(base)} cm`;
}
function imperialOut(kind, base, container) {
  if (kind === "mass") {
    const oz = base / 28.3495;
    if (oz >= 16) return `${fmtNum(roundTo(oz / 16, 0.25))} lb`;
    const r = oz < 1 ? roundTo(oz, 0.125) : oz < 4 ? roundTo(oz, 0.25) : roundTo(oz, 0.5);
    return r ? `${fmtNum(r)} oz` : null;
  }
  if (kind === "vol") {
    if (container) return `${Math.round(base / 29.5735)} fl oz`;
    if (base < 15) { const t = roundTo(base / 4.93, 0.25); return t ? `${fmtNum(t)} tsp` : null; }
    if (base < 45) return `${fmtNum(roundTo(base / 14.79, 0.5))} tbsp`;
    const cups = base / 236.6;
    if (cups > 8) return `${fmtNum(roundTo(base / 946.353, 0.25))} quarts`;
    const c = roundTo(cups, cups < 1 ? 1 / 12 : 0.25);
    const q = Math.abs(c - 1 / 3) < .01 || Math.abs(c - 2 / 3) < .01 ? c : roundTo(cups, 0.25);
    return `${fmtNum(q)} ${q > 1 ? "cups" : "cup"}`;
  }
  if (kind === "len") {
    const inch = base / 2.54;
    const r = inch < 2 ? Math.max(roundTo(inch, 0.25), 0.125) : roundTo(inch, 0.5);
    return `${fmtNum(r)} inch`;
  }
}
function unitInfo(u) {
  const t = u.replace(/\s+/g, " ").trim();
  for (const [kind, sys, f, re] of UNIT_RES) if (re.test(t)) return { kind, sys, f };
  return null;
}
/* each quantity in a line: where it is, what it measures, and how it reads in the other system */
function quantities(line) {
  const out = [];
  for (const m of line.matchAll(QTY_RE)) {
    const [whole, qty, , unit] = m;
    const info = unitInfo(unit);
    if (!info) continue;
    const parts = qty.split(/(\s*(?:-|–|to|[x×])\s*)/);
    const nums = parts.filter((_, i) => i % 2 === 0).map(numVal);
    if (nums.some((n) => !Number.isFinite(n) || n <= 0)) continue;
    // a bare "C" / "F" only counts as a temperature for oven-ish numbers
    if (info.kind === "temp" && /^[CF]$/.test(unit) && (nums[0] < 40 || /\s/.test(m[2]))) continue;
    if (unit === '"' && !/^\s*$/.test(m[2])) continue;
    let start = m.index;
    // "2 x 400 ml cans": the 2 is a count, only the 400 ml is a measure
    if (info.kind !== "len" && parts.length > 1 && /[x×]/.test(parts[1])) {
      const lead = parts.slice(0, -1).join("");
      start += lead.length; parts.splice(0, parts.length - 1); nums.splice(0, nums.length - 1);
    }
    out.push({ start, end: m.index + whole.length, qty, parts, nums, unit, ...info });
  }
  return out;
}
function convertQty(q, system, after) {
  if (q.kind === "temp") {
    const toF = system === "imperial";
    const conv = q.nums.map((n) => {
      const v = toF ? n * 9 / 5 + 32 : (n - 32) * 5 / 9;
      return toF ? (n >= 120 ? roundTo(v, 25) : roundTo(v, 5)) : (n >= 250 ? roundTo(v, 10) : roundTo(v, 5));
    });
    return joinParts(q, conv.map(String)) + (toF ? "°F" : "°C");
  }
  const base = q.nums.map((n) => n * q.f);
  if (system === "metric") {
    const outs = base.map((b) => metricOut(q.kind, b));
    return joinUnits(q, outs);
  }
  const container = q.kind === "vol" && /^\s*\)?\s*(?:\w+\s+)?(?:cans?|tins?|jars?|bottles?|cartons?|packets?|tubs?|pots?)\b/i.test(after);
  const outs = base.map((b) => imperialOut(q.kind, b, container));
  if (outs.some((o) => !o)) return null;
  return joinUnits(q, outs);
}
function joinParts(q, vals) {
  return q.parts.map((p, i) => (i % 2 ? p : vals[i / 2])).join("");
}
/* "200-250 g" → "7-9 oz": keep one unit at the end when the conversions share one */
function joinUnits(q, outs) {
  if (outs.length === 1) return outs[0];
  const units = outs.map((o) => o.replace(/^[\d.,½⅓⅔¼¾⅛⅜⅝⅞]+\s*/, ""));
  if (units.every((u) => u === units.at(-1))) return joinParts(q, outs.map((o) => o.slice(0, o.length - units.at(-1).length).trim())) + " " + units.at(-1);
  return joinParts(q, outs);
}
function convertUnits(line, system = S.prefs?.units) {
  if (!line || (system !== "metric" && system !== "imperial")) return line;
  const qs = quantities(line);
  if (!qs.length) return line;
  const other = system === "metric" ? "imperial" : "metric";
  const drop = new Set();
  const cut = []; // [start, end, replacement]
  // "250 g (9 oz)", "180°C/350°F", "1 cup (250 ml)": keep whichever side already suits, drop the other
  for (let i = 0; i + 1 < qs.length; i++) {
    const a = qs[i], b = qs[i + 1];
    const between = line.slice(a.end, b.start);
    const sep = between.match(/^\s*(\(|\/|or)\s*$/);
    if (!sep) continue;
    const neutralA = a.sys !== other, neutralB = b.sys !== other;
    if (a.sys === b.sys || (a.kind !== b.kind && !(a.kind === "temp" || b.kind === "temp") && !(a.kind === "vol" || b.kind === "vol"))) continue;
    if (a.sys === other && neutralB) {
      // drop a and the opening separator; tidy what follows b
      let end = b.end, tail = "";
      if (sep[1] === "(") {
        const rest = line.slice(b.end);
        const close = rest.match(/^\s*\)/);
        if (close) end = b.end + close[0].length;
        else { const lead = rest.match(/^\s*[\/,;]?\s*/); end = b.end + lead[0].length; tail = " ("; }
      }
      cut.push([a.start, end, line.slice(b.start, b.end) + tail]);
      drop.add(a); drop.add(b); i++;
    } else if (b.sys === other && neutralA) {
      let end = b.end, start = a.end;
      if (sep[1] === "(") {
        const rest = line.slice(b.end);
        const close = rest.match(/^\s*\)/);
        if (close) end = b.end + close[0].length;
        else { start = a.end + between.length; end = b.end + (rest.match(/^\s*[\/,;]?\s*/)[0].length); }
      }
      cut.push([start, end, ""]);
      drop.add(a); drop.add(b); i++;
    }
  }
  for (const q of qs) {
    if (drop.has(q) || q.sys !== other) continue;
    const conv = convertQty(q, system, line.slice(q.end));
    if (conv) cut.push([q.start, q.end, conv]);
  }
  cut.sort((x, y) => y[0] - x[0]);
  let out = line;
  for (const [s, e, r] of cut) out = out.slice(0, s) + r + out.slice(e);
  return out;
}
const showQty = (line, factor = 1) => convertUnits(scaleLine(line, factor));

/* ---------------------------------------------------------------- router */
async function route() {
  const h = location.hash.replace(/^#\/?/, "") || "plan";
  const [page, a, b] = h.split("/");
  $$("#tabs a").forEach((x) => x.classList.toggle("active", x.dataset.tab === (page === "recipe" ? "recipes" : page)));
  $("#adminTab")?.classList.toggle("active", page === "admin");
  $("#helpBtn")?.classList.toggle("active", page === "help");
  closeSheet();
  cancelSwap();
  clearInterval(S.poll);
  if (page === "help") { try { await renderHelp(); } catch (e) { fail(e); } window.scrollTo(0, 0); return; }
  if (page === "whats-new") { try { await renderWhatsNew(); } catch (e) { fail(e); } window.scrollTo(0, 0); return; }
  if (!S.user) return;
  try {
    if (page === "admin") { await renderAdmin(a); window.scrollTo(0, 0); refreshInboxBadge(); return; }
    if (page === "ai-access" && S.user.family_id) { await renderAiAccess(); window.scrollTo(0, 0); return; }
    if (!S.user.family_id) { noFamilyPage(); return; }
    if (page === "plan") await renderPlan(a);
    else if (page === "recipes") await renderRecipes();
    else if (page === "recipe" && a === "new") renderRecipeForm({ ingredients: [], instructions: [], tags: [] });
    else if (page === "recipe" && b === "edit") renderRecipeForm(await GET(`/recipes/${a}`));
    else if (page === "recipe") await renderRecipe(a);
    else if (page === "shopping") await renderShopping();
    else if (page === "settings") await renderSettings();
    else location.hash = "#/plan";
  } catch (e) { fail(e); }
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);

/* ================================================================ PLAN */
const PLAN_MODES = { week: "Week", next7: "Next 7 days", month: "Month" };
function savedMode() { try { return localStorage.getItem("planMode"); } catch { return null; } }
function saveMode(m) { try { localStorage.setItem("planMode", m); } catch { /* private mode */ } }
const monthFirst = (s) => s.slice(0, 8) + "01";
const monthLast = (s) => { const d = parse(monthFirst(s)); return iso(new Date(d.getFullYear(), d.getMonth() + 1, 0)); };

/* the dates on screen, plus the 7-day block used by "Suggest" and "Add to list" */
function planRange(mode, anchor) {
  const t = todayIso();
  if (mode === "next7") return { start: anchor, end: addDays(anchor, 6), block: anchor };
  if (mode === "month") {
    const ms = monthFirst(anchor), me = monthLast(anchor);
    const block = t >= ms && t <= me ? t : ms;
    return { start: weekStartOf(ms), end: addDays(weekStartOf(me), 6), monthStart: ms, monthEnd: me, block };
  }
  const ws = weekStartOf(anchor);
  return { start: ws, end: addDays(ws, 6), block: ws };
}

async function renderPlan(anchor) {
  S.mode = S.mode || savedMode() || "week";
  if (!PLAN_MODES[S.mode]) S.mode = "week";
  const t = todayIso();
  S.anchor = anchor || S.anchor || (S.mode === "week" ? weekStartOf(t) : t);
  const R = planRange(S.mode, S.anchor);
  S.weekStart = R.block;
  const blockEnd = addDays(R.block, 6);
  const [entries, notes] = await Promise.all([GET(`/plan?start=${R.start}&end=${R.end}`), GET(`/day-notes?start=${R.start}&end=${R.end}`)]);
  S.notes = notes;
  const meals = ORDERED_MEALS.filter((m) => mealsOn().includes(m));
  const extraMeals = [...new Set(entries.map((e) => e.meal))].filter((m) => !meals.includes(m));
  const allMeals = [...meals, ...extraMeals];
  const sd = parse(R.start), ed = parse(R.end);
  let label, nowBtn = "", prevLbl, nextLbl;
  if (S.mode === "month") {
    const md = parse(R.monthStart);
    label = `${["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][md.getMonth()]} ${md.getFullYear()}`;
    if (t < R.monthStart || t > R.monthEnd) nowBtn = "This month";
    prevLbl = "Previous month"; nextLbl = "Next month";
  } else {
    label = sd.getMonth() === ed.getMonth() ? `${sd.getDate()}–${ed.getDate()} ${MON[ed.getMonth()]}` : `${sd.getDate()} ${MON[sd.getMonth()]} – ${ed.getDate()} ${MON[ed.getMonth()]}`;
    if (S.mode === "week" && (t < R.start || t > R.end)) nowBtn = "This week";
    if (S.mode === "next7" && R.start !== t) nowBtn = "From today";
    prevLbl = "Previous 7 days"; nextLbl = "Next 7 days";
  }
  const blockHasRecipes = entries.some((e) => e.recipe_id);
  const listLbl = "Add to shopping list";
  const filled = entries.filter((e) => S.mode !== "month" || (e.date >= R.monthStart && e.date <= R.monthEnd)).length;

  view.innerHTML = `
  <div class="pagehead">
    <div class="weeknav">
      <button class="btn icon" data-nav="-1" aria-label="${prevLbl}">${ic("left")}</button>
      <h1>${label}</h1>
      <button class="btn icon" data-nav="1" aria-label="${nextLbl}">${ic("right")}</button>
      ${nowBtn ? `<button class="btn small" data-nav="now">${nowBtn}</button>` : ""}
    </div>
    <div class="spacer"></div>
    <span class="seg modeseg" id="modeSeg" role="tablist">${Object.entries(PLAN_MODES).map(([k, v]) => `<button role="tab" data-mode="${k}" class="${k === S.mode ? "on" : ""}" aria-selected="${k === S.mode}">${v}</button>`).join("")}</span>
    <div class="plan-actions">
      ${S.status.ai ? `<button class="btn ai" id="suggestWeek">${ic("sparkle")} Suggest meals</button>` : ""}
      <button class="btn" id="weekToList" aria-label="${listLbl}" title="Choose which meals to shop for" ${blockHasRecipes ? "" : "disabled"}>${ic("cart")}<span class="lbl"> ${listLbl}</span></button>
      ${S.mode !== "month" ? `<button class="btn icon" id="weekMore" aria-label="More">${ic("dots")}</button>` : ""}
    </div>
  </div>
  ${S.mode === "month" ? monthHtml(R, entries, allMeals, t, notes) : weekHtml(R.start, entries, allMeals, t, notes)}
  <p class="hint">${filled ? `${filled} meal${filled > 1 ? "s" : ""} planned. ` : ""}${S.mode === "month" && innerWidth <= 760
    ? "Tap a day to see, add or change its meals."
    : `Drag a meal onto another day to move it, or onto another meal to swap them${"ontouchstart" in window ? " (press and hold to pick it up)" : ""}. Tap a meal for more options.`}</p>`;

  $$("[data-nav]").forEach((b) => b.addEventListener("click", () => {
    const v = b.dataset.nav;
    let a;
    if (v === "now") a = S.mode === "week" ? weekStartOf(t) : t;
    else if (S.mode === "month") { const d = parse(monthFirst(S.anchor)); d.setMonth(d.getMonth() + Number(v)); a = iso(d); }
    else a = addDays(S.mode === "week" ? R.start : S.anchor, 7 * Number(v));
    location.hash = `#/plan/${a}`;
  }));
  $$("#modeSeg button").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.mode === S.mode) return;
    S.mode = b.dataset.mode; saveMode(S.mode);
    // keep the dates in view as close as possible when switching
    const keep = t >= R.start && t <= R.end ? t : (S.mode === "month" ? R.block : R.start);
    S.anchor = S.mode === "week" ? weekStartOf(keep) : keep;
    history.replaceState(null, "", `#/plan/${S.anchor}`);
    renderPlan(S.anchor).catch(fail);
  }));
  $$("[data-add]").forEach((b) => b.addEventListener("click", (ev) => { ev.stopPropagation(); const [d, m] = b.dataset.add.split("|"); openAddSheet(d, m); }));
  $$("[data-daymenu]").forEach((b) => b.addEventListener("click", (ev) => { ev.stopPropagation(); openDayMenu(b.dataset.daymenu, entries); }));
  $$("[data-note]").forEach((b) => b.addEventListener("click", (ev) => { ev.stopPropagation(); openNoteSheet(b.dataset.note); }));
  $$("[data-cell]").forEach((c) => c.addEventListener("click", (ev) => {
    if (ev.target.closest(".entry") && innerWidth > 760) return;
    openDaySheet(c.dataset.cell, entries, allMeals);
  }));
  $("#suggestWeek")?.addEventListener("click", () => openSuggestSheet());
  $("#weekToList").addEventListener("click", () => openListPicker(S.mode === "month" ? (t > R.monthStart && t <= R.monthEnd ? t : R.monthStart) : R.start, S.mode === "month" ? R.monthEnd : R.end));
  $("#weekMore")?.addEventListener("click", () => openWeekMenu(entries.filter((e) => e.date >= R.block && e.date <= blockEnd)));
  const byId = Object.fromEntries(entries.map((e) => [e.id, e]));
  $$(".entry").forEach((el) => {
    const e = byId[el.dataset.id];
    enableDrag(el);
    el.addEventListener("click", (ev) => {
      if (S.mode === "month" && innerWidth <= 760) return; // the cell handles taps on phones
      ev.stopPropagation();
      if (el.dataset.justDragged) { delete el.dataset.justDragged; return; }
      if (S.swapFrom) return finishSwap(e);
      openEntrySheet(e);
    });
  });
}

function weekHtml(start, entries, allMeals, t, notes = {}) {
  const days = [...Array(7)].map((_, i) => addDays(start, i));
  return `<div class="week" id="week">
    ${days.map((d) => {
      const dt = parse(d);
      return `<div class="day card ${d === t ? "today" : ""} ${d < t ? "past" : ""}" data-day="${d}">
        <div class="dayhead"><span class="dn"><span class="long">${DOW_LONG[dt.getDay()]}</span><span class="short">${DOW[dt.getDay()]}</span></span><span class="dd">${dt.getDate()}<span class="mon"> ${MON[dt.getMonth()]}</span></span>${d === t ? `<span class="todaypill">Today</span>` : ""}
          ${notes[d] ? "" : `<button class="notebtn" data-note="${d}" title="Add a note for this day">${ic("edit")}<span>Note</span></button>`}
          <button class="btn ghost icon small" data-daymenu="${d}" aria-label="Day options">${ic("dots")}</button></div>
        ${notes[d] ? `<button class="daynote" data-note="${d}" title="Edit note">${ic("edit")}<span>${esc(notes[d])}</span></button>` : ""}<div class="daybody">
        ${allMeals.map((m) => `
          <div class="slot" data-slot="${d}|${m}">
            ${allMeals.length > 1 ? `<div class="slot-label">${MEAL_LABEL[m] || m}</div>` : ""}
            ${entries.filter((e) => e.date === d && e.meal === m).map(entryHtml).join("")}
            <button class="addbtn" data-add="${d}|${m}">${ic("plus")} Add</button>
          </div>`).join("")}
      </div></div>`;
    }).join("")}
  </div>`;
}

function monthHtml(R, entries, allMeals, t, notes = {}) {
  const days = [];
  for (let d = R.start; d <= R.end; d = addDays(d, 1)) days.push(d);
  const heads = [...Array(7)].map((_, i) => DOW[parse(addDays(R.start, i)).getDay()]);
  return `<div class="month" id="month">
    ${heads.map((h) => `<div class="mdow">${h}</div>`).join("")}
    ${days.map((d) => {
      const out = d < R.monthStart || d > R.monthEnd;
      const dayEntries = entries.filter((e) => e.date === d);
      return `<div class="mcell ${out ? "out" : ""} ${d === t ? "today" : ""} ${d < t ? "past" : ""}" data-cell="${d}" tabindex="0" aria-label="${fmtDay(d)}, ${dayEntries.length} meal${dayEntries.length === 1 ? "" : "s"}">
        <span class="mnum">${parse(d).getDate()}</span>
        ${notes[d] ? `<span class="mnote" title="${esc(notes[d])}">${esc(notes[d])}</span>` : ""}
        ${allMeals.map((m) => `<div class="slot mslot" data-slot="${d}|${m}">${dayEntries.filter((e) => e.meal === m).map(miniHtml).join("")}</div>`).join("")}
      </div>`;
    }).join("")}
  </div>`;
}
function miniHtml(e) {
  const colour = e.recipe_id ? thumbStyle(e.title) : `background-color:${e.notes ? "var(--butter)" : "var(--muted)"}`;
  return `<div class="entry mini ${e.status}" data-id="${e.id}" title="${esc(e.title)}"><span class="dot" style="${colour}"></span><span class="et">${esc(e.title)}</span></div>`;
}

/* one day's meals in a sheet (used by the month view) */
function openDaySheet(d, entries, allMeals) {
  const list = entries.filter((e) => e.date === d);
  openSheet(`
    <h2>${fmtDay(d)}</h2><div class="sub">${list.length ? `${list.length} meal${list.length === 1 ? "" : "s"} planned` : "Nothing planned yet"}</div>
    <button class="daynote wide" data-dnote="${d}">${ic("edit")}<span>${S.notes?.[d] ? esc(S.notes[d]) : "Add a note for this day"}</span></button>
    ${allMeals.map((m) => `
      ${allMeals.length > 1 ? `<div class="label">${MEAL_LABEL[m] || m}</div>` : ""}
      ${list.filter((e) => e.meal === m).map((e) => `
        <div class="pick" data-eid="${e.id}" tabindex="0">
          ${e.recipe_id ? `<span class="thumb" style="${picStyle(e)}">${picText(e)}</span>` : `<span class="thumb ${e.notes ? "idea" : "free"}">${ic(e.notes ? "sparkle" : "pot")}</span>`}
          <div><div class="pt">${esc(e.title)}${e.status === "cooked" ? ` <span style="color:var(--basil)">${ic("check")}</span>` : ""}</div>
          <div class="pm">${[mins(e.total_mins), e.servings ? `serves ${e.servings}` : "", !e.recipe_id && e.notes ? "New idea" : ""].filter(Boolean).join(" · ")}</div></div>
        </div>`).join("")}
      <button class="addbtn" data-dadd="${m}" style="margin-top:6px">${ic("plus")} Add ${allMeals.length > 1 ? (MEAL_LABEL[m] || m).toLowerCase() : "a meal"}</button>`).join("")}
    <div class="actions"><button class="btn" id="dayOpts">${ic("dots")} Day options (swap day, clear, suggest…)</button></div>`,
  (root) => {
    $$("[data-eid]", root).forEach((p) => p.addEventListener("click", () => openEntrySheet(list.find((e) => e.id === Number(p.dataset.eid)))));
    $$("[data-dadd]", root).forEach((b) => b.addEventListener("click", () => openAddSheet(d, b.dataset.dadd)));
    $("#dayOpts", root).addEventListener("click", () => openDayMenu(d, entries));
    $("[data-dnote]", root).addEventListener("click", () => openNoteSheet(d));
  });
}

function entryHtml(e) {
  const thumb = e.recipe_id ? `<span class="thumb" style="${picStyle(e)}">${picText(e)}</span>`
    : e.notes ? `<span class="thumb idea">${ic("sparkle")}</span>` : `<span class="thumb free">${ic("pot")}</span>`;
  const meta = [e.total_mins ? ic("clock") + mins(e.total_mins) : "", e.servings ? ic("users") + e.servings : "", !e.recipe_id && e.notes ? "New idea" : "", e.listed_at ? `<span class="onlist">${ic("cart")}on list</span>` : ""].filter(Boolean).join(" ");
  return `<div class="entry ${e.status} ${e.recipe_id ? "" : "noref"} ${e.listed_at ? "listed" : ""}" data-id="${e.id}" tabindex="0" ${e.listed_at ? `title="Ingredients added to the shopping list"` : ""}>
    ${thumb}<div style="min-width:0"><div class="et">${esc(e.title)}</div>${meta ? `<div class="em">${meta}</div>` : ""}</div>${e.status === "cooked" ? `<span class="tick">${ic("check")}</span>` : ""}</div>`;
}

async function refreshPlan() { if ((location.hash || "#/plan").startsWith("#/plan")) await renderPlan(S.anchor); }

/* ---- drag & drop (pointer events: works with mouse and touch) */
let drag = null;
document.addEventListener("touchmove", (e) => { if (drag?.active) e.preventDefault(); }, { passive: false });
document.addEventListener("contextmenu", (e) => { if (e.target.closest(".entry")) e.preventDefault(); });

function enableDrag(el) {
  el.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || S.swapFrom) return;
    const touch = e.pointerType !== "mouse";
    drag = { el, id: Number(el.dataset.id), x0: e.clientX, y0: e.clientY, x: e.clientX, y: e.clientY, active: false, touch, pid: e.pointerId };
    if (touch) drag.timer = setTimeout(() => startDrag(), 280);
  });
}
function startDrag() {
  if (!drag || drag.active) return;
  drag.active = true;
  const r = drag.el.getBoundingClientRect();
  drag.dx = drag.x - r.left; drag.dy = drag.y - r.top;
  drag.ghost = drag.el.cloneNode(true);
  drag.ghost.classList.add("drag-ghost");
  drag.ghost.style.width = Math.min(r.width, 280) + "px";
  document.body.appendChild(drag.ghost);
  drag.el.classList.add("dragging");
  document.body.classList.add("dragging-active");
  navigator.vibrate?.(15);
  moveGhost();
  autoScroll();
}
function moveGhost() {
  if (!drag?.ghost) return;
  drag.ghost.style.left = drag.x - drag.dx + "px";
  drag.ghost.style.top = drag.y - drag.dy + "px";
  $$(".drop-hint, .drop-swap").forEach((x) => x.classList.remove("drop-hint", "drop-swap"));
  const t = dropTarget();
  if (t?.entry) t.entry.classList.add("drop-swap");
  else if (t?.slot) t.slot.classList.add("drop-hint");
}
function dropTarget() {
  const under = document.elementFromPoint(drag.x, drag.y);
  if (!under) return null;
  const entry = under.closest(".entry");
  if (entry && entry !== drag.el && !entry.classList.contains("drag-ghost")) return { entry, slot: entry.closest(".slot") };
  let slot = under.closest(".slot");
  if (!slot) { const day = under.closest(".day, .mcell"); if (day) slot = $(".slot", day); }
  return slot ? { slot } : null;
}
function autoScroll() {
  if (!drag?.active) return;
  const edge = 70, h = window.innerHeight;
  if (drag.y < edge) window.scrollBy(0, -12);
  else if (drag.y > h - edge - (innerWidth <= 760 ? 64 : 0)) window.scrollBy(0, 12);
  requestAnimationFrame(autoScroll);
}
document.addEventListener("pointermove", (e) => {
  if (!drag || e.pointerId !== drag.pid) return;
  drag.x = e.clientX; drag.y = e.clientY;
  const dist = Math.hypot(drag.x - drag.x0, drag.y - drag.y0);
  if (!drag.active) {
    if (dist > 8) { if (drag.touch) { clearTimeout(drag.timer); drag = null; } else startDrag(); }
    return;
  }
  e.preventDefault();
  moveGhost();
});
document.addEventListener("pointerup", (e) => endDrag(e, true));
document.addEventListener("pointercancel", (e) => endDrag(e, false));
async function endDrag(e, drop) {
  if (!drag || e.pointerId !== drag.pid) return;
  const d = drag; drag = null;
  clearTimeout(d.timer);
  if (!d.active) return;
  const t = drop ? (() => { drag = d; const r = dropTarget(); drag = null; return r; })() : null;
  d.ghost?.remove();
  d.el.classList.remove("dragging");
  document.body.classList.remove("dragging-active");
  $$(".drop-hint, .drop-swap").forEach((x) => x.classList.remove("drop-hint", "drop-swap"));
  d.el.dataset.justDragged = "1";
  setTimeout(() => delete d.el.dataset.justDragged, 50);
  if (!t) return;
  try {
    if (t.entry) {
      await POST("/plan/swap", { a: d.id, b: Number(t.entry.dataset.id) });
      toast("Swapped");
    } else {
      const [date, meal] = t.slot.dataset.slot.split("|");
      const src = d.el.closest(".slot").dataset.slot;
      if (src === t.slot.dataset.slot) return;
      await POST("/plan/move", { id: d.id, date, meal });
      toast(`Moved to ${fmtDay(date)}`);
    }
    await refreshPlan();
  } catch (err) { fail(err); }
}

/* ---- swap mode (tap-based alternative to dragging) */
function startSwap(e) {
  S.swapFrom = e;
  closeSheet();
  const b = $("#banner");
  b.innerHTML = `<span>Tap the meal to swap with <b>${esc(e.title)}</b></span><button id="swapCancel">Cancel</button>`;
  b.hidden = false;
  $("#swapCancel").onclick = cancelSwap;
  $(`.entry[data-id="${e.id}"]`)?.classList.add("swap-src");
}
function cancelSwap() {
  const swapping = !!S.swapFrom;
  S.swapFrom = null;
  if (swapping) $("#banner").hidden = true;  // the banner may be showing something else, like the guide prompt
  $$(".swap-src").forEach((x) => x.classList.remove("swap-src"));
}
async function finishSwap(target) {
  const a = S.swapFrom; cancelSwap();
  if (a.id === target.id) return;
  try { await POST("/plan/swap", { a: a.id, b: target.id }); toast("Swapped"); await refreshPlan(); } catch (e) { fail(e); }
}

/* ---- add a meal to a slot */
async function loadRecipes(force) {
  if (!S.recipes || force) S.recipes = await GET("/recipes");
  return S.recipes;
}
async function openAddSheet(date, meal, replaceEntry) {
  const recipes = await loadRecipes(true);
  const title = replaceEntry ? `Change ${esc(replaceEntry.title)}` : `Add ${MEAL_LABEL[meal]?.toLowerCase() || meal}`;
  openSheet(`
    <h2>${title}</h2><div class="sub">${fmtDay(date)}</div>
    <input type="search" id="pickQ" placeholder="Search your recipes…" autofocus>
    <div class="row" style="margin-top:10px">
      ${["Leftovers", "Takeaway", "Eating out", "Something easy"].map((x) => `<span class="chip" data-quick="${x}">${x}</span>`).join("")}
      ${S.status.ai ? `<span class="chip ai" id="aiPick">${ic("sparkle")} Ideas for this ${esc(meal)}</span>` : ""}
    </div>
    <div class="pick-list" id="pickList"></div>
    <div class="row" style="margin-top:10px"><input type="text" id="freeText" placeholder="Or type anything, e.g. Tacos" style="flex:1"><button class="btn primary" id="freeAdd">Add</button></div>`,
  (root) => {
    const sorted = [...recipes].sort((a, b) => (b.favourite - a.favourite) || ((b.rating || 0) - (a.rating || 0)) || ((a.last_cooked || "") < (b.last_cooked || "") ? -1 : 1));
    const draw = (q) => {
      q = q.toLowerCase();
      const list = sorted.filter((r) => !q || r.title.toLowerCase().includes(q) || r.tags.some((t) => t.includes(q)));
      $("#pickList", root).innerHTML = list.length ? list.slice(0, 60).map((r) => `
        <div class="pick" data-rid="${r.id}" tabindex="0">
          <span class="thumb" style="${picStyle(r)}">${picText(r)}</span>
          <div><div class="pt">${esc(r.title)}${r.favourite ? ` <span style="color:var(--tomato)">${ic("heart", "fill")}</span>` : ""}</div>
          <div class="pm">${[mins(r.total_mins), r.last_cooked ? "had " + ago(r.last_cooked) : "not had yet", r.next_planned ? "planned " + fmtDay(r.next_planned) : ""].filter(Boolean).join(" · ")} ${roStars(r.rating)}</div></div>
        </div>`).join("") : `<div class="empty small">${recipes.length ? "No matches." : 'No recipes yet. Import some from the <a href="#/recipes">Recipes</a> tab.'}</div>`;
    };
    draw("");
    $("#pickQ", root).addEventListener("input", (e) => draw(e.target.value));
    const choose = async (body) => {
      try {
        if (replaceEntry) await PATCH(`/plan/${replaceEntry.id}`, { recipe_id: body.recipe_id || null, title: body.title, notes: body.notes ?? replaceEntry.notes });
        else await POST("/plan", { date, meal, ...body });
        closeSheet(); await refreshPlan();
      } catch (e) { fail(e); }
    };
    $("#pickList", root).addEventListener("click", (e) => { const p = e.target.closest("[data-rid]"); if (p) choose({ recipe_id: Number(p.dataset.rid) }); });
    $$("[data-quick]", root).forEach((c) => c.addEventListener("click", () => choose({ title: c.dataset.quick })));
    const free = () => { const v = $("#freeText", root).value.trim(); if (v) choose({ title: v }); };
    $("#freeAdd", root).addEventListener("click", free);
    $("#freeText", root).addEventListener("keydown", (e) => e.key === "Enter" && free());
    $("#aiPick", root)?.addEventListener("click", () => openSuggestSheet({ start: date, days: 1, meals: [meal], options: 3, replace: replaceEntry }));
  });
}

/* ---- tap a meal */
function openEntrySheet(e) {
  const base = S.mode === "week" ? weekStartOf(e.date) : S.mode === "next7" ? S.anchor : weekStartOf(e.date);
  const weekDays = [...Array(14)].map((_, i) => addDays(base, i));
  const hh = S.prefs.household_size || 4;
  openSheet(`
    <h2>${esc(e.title)}</h2>
    <div class="sub">${fmtDay(e.date)} · ${MEAL_LABEL[e.meal] || e.meal}${e.total_mins ? " · " + mins(e.total_mins) : ""}</div>
    ${!e.recipe_id && e.notes ? `<div class="ai-note">${ic("sparkle")}<span>${esc(e.notes)}</span></div>` : ""}
    <div class="row" style="margin-bottom:12px">
      ${e.recipe_id ? `<a class="btn primary" href="#/recipe/${e.recipe_id}?servings=${e.servings || hh}">${ic("book")} Open recipe</a>` : ""}
      ${!e.recipe_id && S.status.ai && !NOT_DISHES.test(e.title) ? `<button class="btn ai" id="findRecipe">${ic("sparkle")} Find recipes online</button>` : ""}
      ${e.recipe_id ? `<button class="btn" id="toList">${ic("cart")} ${e.listed_at ? "Add to list again" : "Add to list"}</button>` : ""}
    </div>
    <div class="label">Move to another day</div>
    <div class="daygrid">${weekDays.slice(0, 7).map((d) => dayBtn(d, e.date)).join("")}</div>
    <div class="daygrid" style="margin-top:4px">${weekDays.slice(7).map((d) => dayBtn(d, e.date)).join("")}</div>
    ${e.recipe_id ? `<div class="row" style="margin-top:14px"><span style="font-weight:600;font-size:14px">Servings</span><span class="stepper"><button data-sv="-1">−</button><span id="sv">${e.servings || hh}</span><button data-sv="1">+</button></span></div>` : ""}
    ${e.date <= todayIso() ? `<div class="row" style="margin-top:14px"><span style="font-weight:600;font-size:14px">How was it?</span>${stars(e.rating)}</div>` : ""}
    <div class="actions">
      <button class="btn" id="swapBtn">${ic("swap")} Swap with another meal</button>
      <button class="btn" id="changeBtn">${ic("edit")} Change to something else</button>
      ${S.status.ai ? `<button class="btn" id="replaceAi">${ic("sparkle")} Suggest a replacement</button>` : ""}
      ${e.date <= todayIso() ? `<button class="btn" id="cookedBtn">${e.status === "cooked" ? ic("undo") + " Mark as not cooked" : ic("check") + " Mark as cooked"}</button><button class="btn" id="skipBtn">${e.status === "skipped" ? ic("undo") + " We did have this" : ic("ban") + " We didn't have this"}</button>` : ""}
      <button class="btn danger" id="removeBtn">${ic("trash")} Remove from plan</button>
    </div>`,
  (root) => {
    $$("[data-move]", root).forEach((b) => b.addEventListener("click", async () => {
      try { await POST("/plan/move", { id: e.id, date: b.dataset.move, meal: e.meal }); closeSheet(); toast(`Moved to ${fmtDay(b.dataset.move)}`); await refreshPlan(); } catch (x) { fail(x); }
    }));
    $$("[data-sv]", root).forEach((b) => b.addEventListener("click", async () => {
      const v = Math.max(1, Number($("#sv", root).textContent) + Number(b.dataset.sv));
      $("#sv", root).textContent = v;
      e.servings = v;
      try { await PATCH(`/plan/${e.id}`, { servings: v }); } catch (x) { fail(x); }
    }));
    bindStars(root, async (v) => { try { await PATCH(`/plan/${e.id}`, { rating: v, status: "cooked" }); e.rating = v; toast("Thanks — that'll help future suggestions"); refreshPlan(); } catch (x) { fail(x); } });
    $("#toList", root)?.addEventListener("click", async (ev) => {
      await busy(ev.currentTarget, async () => {
        try { const r = await POST("/shopping/from-recipe", { recipe_id: e.recipe_id, servings: e.servings || hh, plan_entry_id: e.id }); shopToast(r); updateBadge(r.items); closeSheet(); refreshPlan(); } catch (x) { fail(x); }
      });
    });
    $("#findRecipe", root)?.addEventListener("click", () => openFindSheet({ query: e.title, description: e.notes, entry: e }));
    $("#swapBtn", root).addEventListener("click", () => startSwap(e));
    $("#changeBtn", root).addEventListener("click", () => openAddSheet(e.date, e.meal, e));
    $("#replaceAi", root)?.addEventListener("click", () => openSuggestSheet({ start: e.date, days: 1, meals: [e.meal], options: 3, replace: e }));
    $("#cookedBtn", root)?.addEventListener("click", async () => { try { await PATCH(`/plan/${e.id}`, { status: e.status === "cooked" ? "planned" : "cooked" }); closeSheet(); refreshPlan(); } catch (x) { fail(x); } });
    $("#skipBtn", root)?.addEventListener("click", async () => { try { await PATCH(`/plan/${e.id}`, { status: e.status === "skipped" ? "planned" : "skipped" }); closeSheet(); refreshPlan(); } catch (x) { fail(x); } });
    $("#removeBtn", root).addEventListener("click", async () => { try { await DEL(`/plan/${e.id}`); closeSheet(); toast("Removed"); refreshPlan(); } catch (x) { fail(x); } });
  });
}
function dayBtn(d, cur) { const dt = parse(d); return `<button data-move="${d}" class="${d === cur ? "cur" : ""}">${DOW[dt.getDay()]}<b>${dt.getDate()}</b></button>`; }

function openDayMenu(d, entries) {
  const base = S.mode === "next7" ? S.anchor : weekStartOf(d);
  const days = [...Array(7)].map((_, i) => addDays(base, i)).filter((x) => x !== d);
  const n = entries.filter((e) => e.date === d).length;
  openSheet(`
    <h2>${fmtDay(d)}</h2><div class="sub">${n} meal${n === 1 ? "" : "s"} planned${S.notes?.[d] ? ` · ${esc(S.notes[d])}` : ""}</div>
    <div class="label">Swap the whole day with</div>
    <div class="daygrid">${days.map((x) => `<button data-swapday="${x}">${DOW[parse(x).getDay()]}<b>${parse(x).getDate()}</b></button>`).join("")}</div>
    <div class="actions">
      <button class="btn" id="dayNote">${ic("edit")} ${S.notes?.[d] ? "Edit the day's note" : "Add a note for this day"}</button>
      ${S.status.ai ? `<button class="btn" id="fillDay">${ic("sparkle")} Suggest for this day</button>` : ""}
      ${n ? `<button class="btn" id="dayList">${ic("cart")} Add this day to the list</button><button class="btn danger" id="clearDay">${ic("trash")} Clear this day</button>` : ""}
    </div>`,
  (root) => {
    $$("[data-swapday]", root).forEach((b) => b.addEventListener("click", async () => {
      try { await POST("/plan/swap-days", { a: d, b: b.dataset.swapday }); closeSheet(); toast(`Swapped ${fmtDay(d)} and ${fmtDay(b.dataset.swapday)}`); refreshPlan(); } catch (x) { fail(x); }
    }));
    $("#fillDay", root)?.addEventListener("click", () => openSuggestSheet({ start: d, days: 1 }));
    $("#dayList", root)?.addEventListener("click", () => openListPicker(d, d));
    $("#dayNote", root).addEventListener("click", () => openNoteSheet(d));
    $("#clearDay", root)?.addEventListener("click", async () => {
      if (!(await askConfirm(`Remove all meals on ${fmtDay(d)}?`))) return;
      try { for (const e of entries.filter((x) => x.date === d)) await DEL(`/plan/${e.id}`); closeSheet(); refreshPlan(); } catch (x) { fail(x); }
    });
  });
}

function openWeekMenu(entries) {
  openSheet(`
    <h2>${fmtDay(S.weekStart)} – ${fmtDay(addDays(S.weekStart, 6))}</h2>
    <div class="actions">
      <button class="btn" id="copyLast">${ic("copy")} Copy the previous 7 days into these days</button>
      <button class="btn" id="copyNext" ${entries.length ? "" : "disabled"}>${ic("copy")} Copy these days to the following 7 days</button>
      <button class="btn danger" id="clearWeek" ${entries.length ? "" : "disabled"}>${ic("trash")} Clear this week</button>
    </div>`,
  (root) => {
    $("#copyLast", root).addEventListener("click", async () => {
      try { const r = await POST("/plan/copy-week", { from_start: addDays(S.weekStart, -7), to_start: S.weekStart }); closeSheet(); toast(`Copied ${r.copied} meals`); refreshPlan(); } catch (x) { fail(x); }
    });
    $("#copyNext", root).addEventListener("click", async () => {
      try { const r = await POST("/plan/copy-week", { from_start: S.weekStart, to_start: addDays(S.weekStart, 7) }); closeSheet(); toast(`Copied ${r.copied} meals to the following week`); } catch (x) { fail(x); }
    });
    $("#clearWeek", root).addEventListener("click", async () => {
      if (!(await askConfirm("Remove every meal planned this week?"))) return;
      try { for (const e of entries) await DEL(`/plan/${e.id}`); closeSheet(); refreshPlan(); } catch (x) { fail(x); }
    });
  });
}

/* choose which planned meals to shop for */
async function openListPicker(start, end) {
  const t = todayIso();
  const all = await GET(`/plan?start=${start}&end=${end}`);
  const meals = all.filter((e) => e.recipe_id);
  const pick = new Set(meals.filter((e) => !e.listed_at && e.date >= t).map((e) => e.id));
  const range = start === end ? fmtDay(start) : `${fmtDay(start)} – ${fmtDay(end)}`;
  openSheet(`
    <h2>Add to shopping list</h2>
    <div class="sub">${range}. Tick the meals you're shopping for now.</div>
    ${meals.length ? `<div class="row" style="margin-bottom:6px"><button class="btn small ghost" id="lpAll">Tick all</button><button class="btn small ghost" id="lpNone">Untick all</button></div>
    <div id="lpList">${meals.map((e) => `
      <label class="lprow"><input type="checkbox" value="${e.id}" ${pick.has(e.id) ? "checked" : ""}>
        <span class="thumb" style="${picStyle(e)}">${picText(e)}</span>
        <span style="flex:1;min-width:0"><span class="lpd">${fmtDay(e.date)}${mealsOn().length > 1 ? " · " + esc(e.meal) : ""}</span><b>${esc(e.title)}</b>
          ${e.listed_at ? `<span class="small onlist">${ic("cart")}already added ${ago(e.listed_at.slice(0, 10))}</span>` : e.date < t ? `<span class="small muted">in the past</span>` : ""}</span>
      </label>`).join("")}</div>
    <div class="row" style="margin-top:14px"><button class="btn primary" id="lpGo"></button></div>`
      : `<p class="muted">No planned meals with recipes in this period.</p>`}
    ${all.length > meals.length ? `<p class="small muted">${all.length - meals.length} meal${all.length - meals.length === 1 ? " has" : "s have"} no recipe (e.g. leftovers), so nothing to add.</p>` : ""}`,
  (root) => {
    if (!meals.length) return;
    const boxes = () => $$("#lpList input", root);
    const label = () => { const n = boxes().filter((b) => b.checked).length; const g = $("#lpGo", root); g.disabled = !n; g.innerHTML = `${ic("cart")} Add ${n} meal${n === 1 ? "" : "s"} to the list`; };
    boxes().forEach((b) => b.addEventListener("change", label));
    $("#lpAll", root).addEventListener("click", () => { boxes().forEach((b) => (b.checked = true)); label(); });
    $("#lpNone", root).addEventListener("click", () => { boxes().forEach((b) => (b.checked = false)); label(); });
    label();
    $("#lpGo", root).addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
      const ids = boxes().filter((b) => b.checked).map((b) => Number(b.value));
      try { const r = await POST("/shopping/from-plan", { start, end, ids }); shopToast(r); updateBadge(r.items); closeSheet(); refreshPlan(); } catch (e) { fail(e); }
    }));
  });
}

/* a note on a day: "Office day", "Appointment at 5"… */
function openNoteSheet(d) {
  const cur = S.notes?.[d] || "";
  openSheet(`
    <h2>Note for ${fmtDay(d)}</h2>
    <div class="sub">Shown on the plan, and meal suggestions take it into account.</div>
    <form id="noteForm">
      <input type="text" id="noteTxt" maxlength="200" value="${esc(cur)}" placeholder="e.g. Office day, appointment at 5" autofocus>
      <div class="chips" style="margin:10px 0 14px">${["Office day", "Late home", "Sport after school", "Guests coming", "Eating out", "Busy evening"].map((x) => `<span class="chip" data-q="${x}">${x}</span>`).join("")}</div>
      <div class="row"><button class="btn primary" type="submit">Save note</button>${cur ? `<button class="btn ghost danger" type="button" id="noteDel">${ic("trash")} Remove note</button>` : ""}</div>
    </form>`, (root) => {
    $$("[data-q]", root).forEach((c) => c.addEventListener("click", () => { const i = $("#noteTxt", root); i.value = i.value ? `${i.value}, ${c.dataset.q.toLowerCase()}` : c.dataset.q; i.focus(); }));
    const save = async (note) => { try { await PUT(`/day-notes/${d}`, { note }); closeSheet(); await refreshPlan(); } catch (x) { fail(x); } };
    $("#noteForm", root).addEventListener("submit", (e) => { e.preventDefault(); save($("#noteTxt", root).value); });
    $("#noteDel", root)?.addEventListener("click", () => save(""));
  });
}

function shopToast(r) {
  const n = r.added + r.merged;
  let msg = `${n} ingredient${n === 1 ? "" : "s"} added to the list`;
  if (r.merged) msg += ` (${r.merged} combined with items already on it)`;
  if (r.skipped?.length) msg += `. Skipped staples: ${r.skipped.slice(0, 4).join(", ")}${r.skipped.length > 4 ? "…" : ""}`;
  toast(msg, 4500);
}

/* ---- AI suggestions */
function openSuggestSheet(opts = {}) {
  const o = { start: S.weekStart, days: 7, meals: null, options: 1, mode: "mix", ...opts };
  // don't plan days that have already gone: start from today when the period has begun
  const t = todayIso(), last = addDays(o.start, o.days - 1);
  if (o.start < t && t <= last) { o.days = Math.round((parse(last) - parse(t)) / 864e5) + 1; o.start = t; }
  const single = o.days === 1;
  const ttl = o.replace ? `Replace ${esc(o.replace.title)}` : single ? `Ideas for ${fmtDay(o.start)}` : `Suggest meals for ${fmtDay(o.start)} – ${fmtDay(addDays(o.start, o.days - 1))}`;
  // state kept across "Try again": what's on screen, everything shown so far, slots still empty
  const st = { list: [], shown: [], unfilled: [], summary: "" };
  openSheet(`
    <h2>${ttl}</h2>
    <div class="sub">${single ? "" : "Fills the empty slots on these days. "}Uses your preferences, ratings and what you've eaten lately.</div>
    <div class="row" style="margin-bottom:10px">
      <span class="seg" id="mode">
        <button data-mode="mix" class="on">Mix</button><button data-mode="library">My recipes only</button><button data-mode="new">New ideas</button>
      </span>
    </div>
    <input type="text" id="extra" placeholder="Anything else? e.g. 'cheap week', 'something with the leftover pumpkin'">
    <div style="margin-top:12px"><button class="btn ai" id="go">${ic("sparkle")} Get suggestions</button></div>
    <div id="results" style="margin-top:14px"></div>`,
  (root) => {
    $$("#mode button", root).forEach((b) => b.addEventListener("click", () => { $$("#mode button", root).forEach((x) => x.classList.toggle("on", x === b)); o.mode = b.dataset.mode; }));
    const fetchSome = async (onlySlots) => {
      const r = await POST("/ai/suggest", { start: o.start, days: o.days, meals: o.meals, options: o.options, mode: o.mode,
        prompt: $("#extra", root).value, replace_ids: o.replace ? [o.replace.id] : [], avoid: st.shown, only_slots: onlySlots || null });
      r.suggestions.forEach((s) => { s.picked = o.options === 1; st.shown.push(s.title); });
      st.unfilled = r.unfilled || [];
      st.summary = r.summary || st.summary;
      return r.suggestions;
    };
    const go = (btn) => busy(btn, async () => {
      try { st.list = await fetchSome(null); if (o.options > 1 && st.list[0]) st.list[0].picked = true; drawSuggestions(root, st, o, again); } catch (e) { fail(e); }
    }, "Thinking…");
    // replace only what isn't ticked, plus any empty slots; never repeat anything already shown
    const again = (btn) => busy(btn, async () => {
      try {
        const keep = o.options > 1 ? [] : st.list.filter((s) => s.picked);
        if (!keep.length) { st.list = await fetchSome(null); if (o.options > 1 && st.list[0]) st.list[0].picked = true; }
        else {
          const slots = [...new Set([...st.list.filter((s) => !s.picked).map((s) => `${s.date}|${s.meal}`), ...st.unfilled])];
          if (!slots.length) return toast("Untick the ones you'd like replaced");
          const fresh = await fetchSome(slots);
          st.list = [...keep, ...fresh].sort((a, b) => (a.date + a.meal).localeCompare(b.date + b.meal));
          if (!fresh.length) toast("No more new ideas for those — try different words or another mode", 4000);
        }
        drawSuggestions(root, st, o, again);
      } catch (e) { fail(e); }
    }, "Thinking…");
    $("#go", root).addEventListener("click", (e) => go(e.currentTarget));
    $("#extra", root).addEventListener("keydown", (e) => e.key === "Enter" && go($("#go", root)));
  });
}
function drawSuggestions(root, st, o, again) {
  const res = $("#results", root);
  const list = st.list;
  if (!list.length) { res.innerHTML = `<div class="empty small">${esc(st.summary || "No suggestions.")}</div>`; return; }
  const pickOne = o.options > 1;
  const anyTicked = list.some((s) => s.picked);
  const unticked = list.filter((s) => !s.picked).length + st.unfilled.length;
  res.innerHTML = `
    ${st.summary ? `<div class="ai-note">${ic("sparkle")}<span>${esc(st.summary)}</span></div>` : ""}
    ${!pickOne ? `<p class="small muted" style="margin:0 0 8px">Untick any you don't want, then <b>Try again</b> to replace just those.</p>` : ""}
    ${list.map((s, i) => `
      <div class="sugg ${s.picked ? "" : "off"}" data-i="${i}">
        <input type="${pickOne ? "radio" : "checkbox"}" name="sg" ${s.picked ? "checked" : ""} aria-label="Choose ${esc(s.title)}">
        <div style="flex:1;min-width:0"><div class="sd">${fmtDay(s.date)}${mealsOn().length > 1 || s.meal !== "dinner" ? " · " + esc(s.meal) : ""}</div>
        <div class="st">${esc(s.title)} <span class="src-badge ${s.recipe_id ? "" : "new"}">${s.found ? "Recipe added" : s.recipe_id ? "Your recipe" : "New idea"}</span></div>
        ${s.description && !s.recipe_id ? `<div class="sr">${esc(s.description)}</div>` : ""}
        <div class="sr">${esc(s.reason)}</div>
        ${!s.recipe_id && S.status.ai ? `<button class="btn small ghost findbtn" data-find="${i}">${ic("sparkle")} Find recipes online</button>` : ""}
        <div class="inlinefind" id="if${i}" hidden></div></div>
      </div>`).join("")}
    ${st.unfilled.length && !pickOne ? `<p class="small muted">${st.unfilled.length} day${st.unfilled.length === 1 ? "" : "s"} still empty: <b>Try again</b> for more ideas.</p>` : ""}
    <div class="row" style="margin-top:12px">
      <button class="btn primary" id="accept" ${anyTicked ? "" : "disabled"}>${o.replace ? "Use this" : pickOne ? "Add to plan" : `Add ${list.filter((s) => s.picked).length} to plan`}</button>
      <button class="btn" id="again" ${!pickOne && anyTicked && !unticked ? "disabled" : ""}>${ic("undo")} ${pickOne || !anyTicked ? "Try again" : unticked ? `Replace ${unticked} unticked` : "Untick any to replace"}</button>
    </div>`;
  $$(".sugg", res).forEach((row) => row.addEventListener("click", (e) => {
    if (e.target.closest("button, a, input[type=search], .inlinefind")) return;
    const s = list[Number(row.dataset.i)];
    if (pickOne) list.forEach((x) => (x.picked = x === s)); else s.picked = !s.picked;
    drawSuggestions(root, st, o, again);
  }));
  $$("[data-find]", res).forEach((b) => b.addEventListener("click", () => inlineFind(root, st, o, again, Number(b.dataset.find))));
  $("#again", res).addEventListener("click", (e) => again(e.currentTarget));
  $("#accept", res).addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
    const chosen = list.filter((s) => s.picked);
    try {
      for (const s of chosen) {
        const body = { recipe_id: s.recipe_id || null, title: s.title, notes: s.recipe_id ? null : s.description || s.reason };
        if (o.replace) await PATCH(`/plan/${o.replace.id}`, body);
        else await POST("/plan", { date: s.date, meal: s.meal, ...body });
      }
      closeSheet();
      toast(`Added ${chosen.length} meal${chosen.length === 1 ? "" : "s"}${chosen.some((s) => !s.recipe_id) ? " — tap a new idea to find real recipes for it" : ""}`, 4000);
      await refreshPlan();
    } catch (e) { fail(e); }
  }));
}
/* find real recipes for one idea, right inside the suggestions */
async function inlineFind(root, st, o, again, i) {
  const s = st.list[i];
  const box = $(`#if${i}`, root);
  const run = async (q) => {
    box.hidden = false;
    box.innerHTML = `<form class="row ifq"><input type="search" value="${esc(q)}" aria-label="Search for"><button class="btn small" type="submit">Search</button></form>
      <div class="finding"><span class="spinner"></span><span>Searching recipe sites… 15–30 seconds.</span></div>`;
    $("form", box).addEventListener("submit", (e) => { e.preventDefault(); const v = $("input", box).value.trim(); if (v) run(v); });
    try {
      const r = await POST("/ai/find-recipes", { query: q, description: s.description || "", count: 3 });
      if (!box.isConnected) return;
      $(".finding", box).outerHTML = r.results.length ? r.results.map((h, k) => `
        <div class="ifr">
          <span class="thumb" style="${h.image_url ? `background-image:url('${esc(h.image_url)}')` : thumbStyle(h.title)}">${h.image_url ? "" : initial(h.title)}</span>
          <div style="flex:1;min-width:0"><div class="fsite">${esc(h.site)}</div><div class="ift">${esc(h.title)}</div>
            <div class="fm">${[h.total_mins ? mins(h.total_mins) : "", h.ingredient_count ? h.ingredient_count + " ingredients" : ""].filter(Boolean).join(" · ")}</div>
            <div class="row" style="margin-top:4px"><button class="btn small primary" data-use="${k}">${h.library_id ? "Use this" : "Use this recipe"}</button><a class="btn small ghost" href="${esc(h.url)}" target="_blank" rel="noopener">${ic("link")} View</a></div></div>
        </div>`).join("") : `<p class="small muted">Nothing found. Try other words.</p>`;
      $$("[data-use]", box).forEach((b) => b.addEventListener("click", () => busy(b, async () => {
        try {
          const rec = await POST("/recipes/import", { url: r.results[Number(b.dataset.use)].url });
          Object.assign(s, { recipe_id: rec.id, title: rec.title, found: true, picked: true, reason: `${s.reason} · recipe from ${r.results[Number(b.dataset.use)].site}` });
          if (o.options > 1) st.list.forEach((x) => (x.picked = x === s));
          toast(`“${rec.title}” added to your library`);
          drawSuggestions(root, st, o, again);
        } catch (x) { fail(x); }
      }, "Adding…")));
    } catch (x) { box.hidden = true; fail(x); }
  };
  if (!box.hidden) { box.hidden = true; return; }
  run(s.title);
}

/* ---- real recipes from the web for an idea */
const NOT_DISHES = /^(leftovers|takeaway|take-away|eating out|eat out|something easy|fend for yourself)$/i;
function openFindSheet({ query, description = "", entry = null }) {
  const forDay = entry ? `${DOW[parse(entry.date).getDay()]} ${parse(entry.date).getDate()} ${MON[parse(entry.date).getMonth()]}` : "";
  openSheet(`
    <h2>Recipes for ${esc(query)}</h2>
    <div class="sub">Real recipes from recipe sites. Have a look, then add the one you like${entry ? ` and it goes into ${esc(forDay)}` : " to your library"}.</div>
    <form class="row" id="findForm" style="margin-bottom:12px"><input type="search" id="findQ" value="${esc(query)}" style="flex:1 1 200px" aria-label="Search for"><button class="btn" type="submit">${ic("sparkle")} Search again</button></form>
    <div id="findRes"></div>
    <div class="row" style="margin-top:14px"><span class="small muted">None of these?</span><button class="btn ghost small" id="aiWrite">${ic("edit")} Have AI write one instead</button></div>`,
  (root) => {
    const res = $("#findRes", root);
    const run = async (q) => {
      res.innerHTML = `<div class="finding"><span class="spinner"></span><span>Searching recipe sites for <b>${esc(q)}</b>… this takes 15–30 seconds.</span></div>`;
      try {
        const r = await POST("/ai/find-recipes", { query: q, description, count: 4 });
        if (!root.isConnected) return;
        res.innerHTML = r.results.length ? r.results.map((h, i) => findCard(h, i, entry, forDay)).join("")
          : `<div class="empty small">Couldn't find recipe pages for that. Try different words, or have AI write one.</div>`;
        $$("[data-pick]", res).forEach((b) => b.addEventListener("click", () => busy(b, async () => {
          const h = r.results[Number(b.dataset.pick)];
          try {
            const saved = await POST("/recipes/import", { url: h.url, plan_entry_id: entry?.id });
            closeSheet();
            toast(entry ? `“${saved.title}” is in your library and planned for ${forDay}` : `Added “${saved.title}” to your library`, 4000);
            if (entry) await refreshPlan(); else location.hash = `#/recipe/${saved.id}`;
          } catch (x) { fail(x); }
        }, "Adding…")));
      } catch (x) { res.innerHTML = ""; fail(x); }
    };
    $("#findForm", root).addEventListener("submit", (e) => { e.preventDefault(); const q = $("#findQ", root).value.trim(); if (q) run(q); });
    $("#aiWrite", root).addEventListener("click", (ev) => busy(ev.currentTarget, async () => {
      try {
        const r = await POST("/ai/generate-recipe", { title: $("#findQ", root).value.trim() || query, description, plan_entry_id: entry?.id });
        closeSheet(); toast(`Saved “${r.title}” to your recipes`);
        if (entry) await refreshPlan(); else location.hash = `#/recipe/${r.id}`;
      } catch (x) { fail(x); }
    }, "Writing…"));
    run(query);
  });
}
function findCard(h, i, entry, forDay) {
  const meta = [h.total_mins ? ic("clock") + mins(h.total_mins) : "", h.servings ? ic("users") + "serves " + h.servings : "", h.ingredient_count ? h.ingredient_count + " ingredients" : ""].filter(Boolean).join("<span class='sep'>·</span>");
  const addLabel = h.library_id ? (entry ? `Use this for ${forDay}` : "Already in your library") : (entry ? `Add and plan for ${forDay}` : "Add to library");
  return `<div class="found">
    <span class="thumb big" style="${h.image_url ? `background-image:url('${esc(h.image_url)}')` : thumbStyle(h.title)}">${h.image_url ? "" : initial(h.title)}</span>
    <div class="fbody">
      <div class="fsite">${esc(h.site)}</div>
      <div class="ft">${esc(h.title)}</div>
      ${meta ? `<div class="fm">${meta}</div>` : ""}
      ${h.why ? `<div class="fw">${esc(h.why)}</div>` : ""}
      ${h.ingredients?.length ? `<details><summary>Ingredients</summary><ul>${h.ingredients.map((x) => `<li>${esc(convertUnits(x))}</li>`).join("")}${h.ingredient_count > h.ingredients.length ? `<li class="muted">and ${h.ingredient_count - h.ingredients.length} more</li>` : ""}</ul></details>` : !h.readable ? `<div class="fw muted">This site doesn't share its recipe details, so it'll be read by AI when added.</div>` : ""}
      <div class="row" style="margin-top:8px">
        ${h.library_id && !entry ? `<a class="btn small" href="#/recipe/${h.library_id}" data-closesheet>${ic("book")} Open it</a>` : `<button class="btn small primary" data-pick="${i}">${ic("plus")} ${esc(addLabel)}</button>`}
        <a class="btn small ghost" href="${esc(h.url)}" target="_blank" rel="noopener">${ic("link")} View on site</a>
      </div>
    </div>
  </div>`;
}
document.addEventListener("click", (e) => { if (e.target.closest("[data-closesheet]")) closeSheet(); });

/* ================================================================ RECIPES */
let recipeFilter = { q: "", tag: "" };
async function renderRecipes() {
  const [recipes, tags] = await Promise.all([loadRecipes(true), GET("/tags")]);
  view.innerHTML = `
    <div class="pagehead"><h1>Recipes</h1><span class="muted">${recipes.length}</span><div class="spacer"></div><a class="btn" href="#/recipe/new">+ Write one</a></div>
    <div class="card importbar">
      <div class="lbl">${ic("link")} Import from a recipe website or a video (YouTube, TikTok, Instagram, Facebook)</div>
      <input type="url" id="importUrl" placeholder="Paste a recipe or video link…" inputmode="url">
      <button class="btn primary" id="importBtn">Import</button>
      ${S.status.ai ? `<button class="btn ghost small" id="pasteBtn">${ic("edit")} or paste recipe text</button>` : ""}
    </div>
    ${S.status.ai ? `<form class="card importbar findbar" id="webFind">
      <div class="lbl">${ic("sparkle")} Find new recipes online</div>
      <input type="search" id="webQ" placeholder="e.g. quick chicken curry, something with pumpkin…">
      <button class="btn ai" type="submit">Search</button>
    </form>` : ""}
    <div class="row" style="margin-bottom:12px">
      <input type="search" id="rq" placeholder="Search your library by name, tag or ingredient" value="${esc(recipeFilter.q)}" style="flex:1 1 240px">
    </div>
    <div class="chips tagchips" style="margin-bottom:16px">
      <span class="chip ${recipeFilter.tag === "" ? "on" : ""}" data-tag="">All</span>
      <span class="chip ${recipeFilter.tag === "__fav" ? "on" : ""}" data-tag="__fav">${ic("heart")} Favourites</span>
      ${tags.slice(0, 18).map((t) => `<span class="chip ${recipeFilter.tag === t ? "on" : ""}" data-tag="${esc(t)}">${esc(t)}</span>`).join("")}
    </div>
    <div class="grid" id="rgrid"></div>`;
  const draw = () => {
    const q = recipeFilter.q.toLowerCase(), tag = recipeFilter.tag;
    const list = recipes.filter((r) => (!q || r.title.toLowerCase().includes(q) || r.tags.some((t) => t.includes(q)) || r.ingredients.some((i) => i.toLowerCase().includes(q)))
      && (!tag || (tag === "__fav" ? r.favourite : r.tags.includes(tag))));
    $("#rgrid").innerHTML = list.length ? list.map((r) => `
      <a class="card rcard" href="#/recipe/${r.id}">
        <div class="img" style="${picStyle(r)}">${picText(r)}${r.favourite ? `<span class="fav">${ic("heart", "fill")}</span>` : ""}${r.shared ? "" : `<span class="priv" title="Family only">${ic("lock")} Family only</span>`}</div>
        <div class="body"><div class="t">${esc(r.title)}</div>
          <div class="m">${[mins(r.total_mins), r.times_cooked ? `had ${r.times_cooked}×, last ${ago(r.last_cooked)}` : "not had yet"].filter(Boolean).join(" · ")}</div>
          ${roStars(r.rating)}</div>
      </a>`).join("") : `<div class="empty" style="grid-column:1/-1">${ic("book")}<br>${recipes.length ? "Nothing matches that." : "No recipes yet. Paste a link from any recipe site above to import your first one."}</div>`;
  };
  draw();
  $("#rq").addEventListener("input", (e) => { recipeFilter.q = e.target.value; draw(); });
  $$("[data-tag]").forEach((c) => c.addEventListener("click", () => { recipeFilter.tag = c.dataset.tag; $$("[data-tag]").forEach((x) => x.classList.toggle("on", x === c)); draw(); }));
  const doImport = () => importUrl($("#importUrl").value.trim(), $("#importBtn"));
  $("#importBtn").addEventListener("click", doImport);
  $("#importUrl").addEventListener("keydown", (e) => e.key === "Enter" && doImport());
  $("#pasteBtn")?.addEventListener("click", openPasteSheet);
  $("#webFind")?.addEventListener("submit", (e) => { e.preventDefault(); const q = $("#webQ").value.trim(); if (q) openFindSheet({ query: q }); });
}
const VIDEO_RE = /(^|\.)(youtube\.com|youtu\.be|tiktok\.com|instagram\.com|facebook\.com|fb\.watch|vimeo\.com|x\.com|twitter\.com|reddit\.com|v\.redd\.it|pinterest\.[a-z.]+|pin\.it|threads\.net)$/i;
const isVideoUrl = (u) => { try { return VIDEO_RE.test(new URL(u).hostname); } catch { return false; } };
const VIA = { AI: " (read by AI)", video: " from the video", captions: " from the video's captions", "the recipe page linked from the video": " from the recipe page linked in the video" };
async function importUrl(url, btn) {
  if (!/^https?:\/\//i.test(url)) return toast("Paste a full link starting with http");
  const vid = isVideoUrl(url);
  const run = async () => {
    try {
      const r = await POST("/recipes/import", { url });
      toast(r.duplicate ? "You already have this one" : `Imported “${r.title}”${VIA[r.imported_with] || ""}`, 4000);
      location.hash = `#/recipe/${r.id}`;
    } catch (e) { fail(e); }
  };
  const label = vid ? "Watching the video… (up to a minute)" : "Importing…";
  if (btn) await busy(btn, run, vid ? "Watching…" : "Importing…");
  else { toast(label, 90000); await run(); }
}
function openPasteSheet() {
  openSheet(`<h2>Paste a recipe</h2><div class="sub">From a message, an Instagram caption, a cookbook photo's text — AI will tidy it into a recipe.</div>
    <textarea id="ptext" style="min-height:220px" autofocus></textarea>
    <div style="margin-top:10px"><button class="btn ai" id="pgo">${ic("sparkle")} Save recipe</button></div>`,
  (root) => $("#pgo", root).addEventListener("click", (e) => busy(e.currentTarget, async () => {
    try { const r = await POST("/recipes/import", { text: $("#ptext", root).value }); closeSheet(); location.hash = `#/recipe/${r.id}`; } catch (x) { fail(x); }
  }, "Reading…")));
}

async function renderRecipe(id) {
  const r = await GET(`/recipes/${id}`);
  const qs = new URLSearchParams(location.hash.split("?")[1] || "");
  const base = r.servings || null;
  let servings = Number(qs.get("servings")) || base || S.prefs.household_size || 4;
  view.innerHTML = `
    <div class="row" style="margin-bottom:10px"><a class="btn ghost small" href="#/recipes">${ic("left")} Recipes</a><div class="spacer"></div>
      ${r.can_edit ? `<a class="btn small" href="#/recipe/${r.id}/edit">${ic("edit")} Edit</a><button class="btn small danger" id="del">${ic("trash")} Delete</button>`
        : `<button class="btn small" id="copyBtn" title="Only ${esc(r.added_by_family || "the family that added it")} can change this recipe">${ic("copy")} Save a copy to edit</button>`}
      <button class="btn small" id="shareLinkBtn" title="${r.shared ? "Send a link anyone can open" : "Family-only recipes can't be shared by link"}">${ic("share")} Share</button></div>
    <div class="recipe-hero ${r.image_url ? "" : "noimg"}">
      ${r.image_url ? `<div class="img" style="${picStyle(r)}"></div>` : ""}
      <div>
        <h1>${esc(r.title)}</h1>
        ${r.source_url ? `<div class="small" style="margin-top:4px"><a href="${esc(r.source_url)}" target="_blank" rel="noopener">${ic("link")} ${isVideoUrl(r.source_url) ? "Watch the video on " : ""}${esc(new URL(r.source_url).hostname.replace(/^(www|m)\./, ""))}</a></div>` : ""}
        <div class="meta">
          ${r.prep_mins ? `<span>Prep ${mins(r.prep_mins)}</span>` : ""}${r.cook_mins ? `<span>Cook ${mins(r.cook_mins)}</span>` : ""}${r.total_mins ? `<span>Total ${mins(r.total_mins)}</span>` : ""}
          ${base ? `<span>Serves ${base}</span>` : ""}
        </div>
        ${r.description ? `<p>${esc(r.description)}</p>` : ""}
        <div class="row" style="margin:10px 0">${stars(r.rating)}<button class="btn small ${r.favourite ? "primary" : ""}" id="fav">${favLabel(r.favourite)}</button></div>
        <div class="chips">${r.tags.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>
        <div class="sharerow ${r.shared ? "" : "private"}">${r.shared ? `${ic("users")} <span>In the shared library: every family can use it.</span>` : `${ic("lock")} <span>Family only: other families can't see it.</span>`}${r.can_edit && (r.family_id === S.user.family_id) ? `<button class="btn small" id="shareBtn">${r.shared ? "Make family only" : "Share with all families"}</button>` : ""}</div>
        <p class="small muted">${r.added_by_family ? `Added by ${esc(r.added_by_family)}. ` : ""}${r.times_cooked ? `You've had it ${r.times_cooked} time${r.times_cooked > 1 ? "s" : ""}, last ${ago(r.last_cooked)}.` : "Not had yet."}${r.next_planned ? ` Planned for ${fmtDay(r.next_planned)}.` : ""}</p>
        <div class="row"><button class="btn primary" id="toPlan">${ic("calendar")} Add to plan</button><button class="btn" id="toList">${ic("cart")} Add to shopping list</button></div>
      </div>
    </div>
    <div class="recipe-cols">
      <div>
        <div class="row"><h2>Ingredients</h2><div class="spacer"></div>
          <span class="stepper"><button data-s="-1" aria-label="Fewer">−</button><span id="srv"></span><button data-s="1" aria-label="More">+</button></span></div>
        ${r.aisles?.some(Boolean) ? `<div class="row" style="margin:6px 0 0"><span class="seg" id="ingView"><button data-v="aisle">By aisle</button><button data-v="recipe">Recipe order</button></span></div>` : ""}
        <ul class="ings" id="ings"></ul>
        <p class="small muted">Untick anything you already have before adding to the list.</p>
      </div>
      <div>
        <h2>Method</h2>
        <ol class="steps">${r.instructions.map((s) => `<li>${esc(convertUnits(s))}</li>`).join("") || "<p class='muted'>No steps saved.</p>"}</ol>
        <div class="row" style="margin-top:18px"><h3>Our notes</h3><span class="small muted">only your family sees these</span><div class="spacer"></div><button class="btn small ghost" id="notesBtn">${ic("edit")} ${r.notes ? "Edit" : "Add"}</button></div>
        ${r.notes ? `<p style="white-space:pre-wrap">${esc(r.notes)}</p>` : `<p class="small muted">Tweaks, what the kids thought…</p>`}
      </div>
    </div>`;
  const drawIngs = () => {
    const f = base ? servings / base : 1;
    $("#srv").textContent = `${servings} serves`;
    const checked = {};
    $$("#ings input").forEach((x) => { checked[x.dataset.i] = x.checked; });
    const li = (i) => `<li><input type="checkbox" data-i="${i}" ${checked[i] === false ? "" : "checked"}><span>${esc(showQty(r.ingredients[i], f))}</span></li>`;
    const byAisle = ingView === "aisle" && r.aisles?.some(Boolean);
    $$("#ingView button").forEach((b) => b.classList.toggle("on", b.dataset.v === (byAisle ? "aisle" : "recipe")));
    if (!byAisle) {
      $("#ings").innerHTML = r.ingredients.map((l, i) => (r.aisles?.[i] === null && /:\s*$/.test(l) ? `<li class="ing-h">${esc(l.replace(/:\s*$/, ""))}</li>` : li(i))).join("");
      return;
    }
    const groups = {};
    r.ingredients.forEach((_, i) => { const a = r.aisles[i]; if (a) (groups[a] ||= []).push(i); });
    const order = Object.keys(groups).sort((a, b) => (AISLES.indexOf(a) + 1 || 99) - (AISLES.indexOf(b) + 1 || 99));
    $("#ings").innerHTML = order.map((a) => `<li class="ing-h">${esc(a)}</li>${groups[a].map(li).join("")}`).join("");
  };
  let ingView = (() => { try { return localStorage.getItem("mp_ingView") || "aisle"; } catch { return "aisle"; } })();
  $$("#ingView button").forEach((b) => b.addEventListener("click", () => {
    ingView = b.dataset.v;
    try { localStorage.setItem("mp_ingView", ingView); } catch { /* private mode */ }
    drawIngs();
  }));
  drawIngs();
  $$("[data-s]").forEach((b) => b.addEventListener("click", () => { servings = Math.max(1, servings + Number(b.dataset.s)); drawIngs(); }));
  bindStars(view, async (v) => { try { await PATCH(`/recipes/${r.id}`, { rating: v }); } catch (e) { fail(e); } });
  $("#fav").addEventListener("click", async (e) => {
    r.favourite = !r.favourite;
    e.currentTarget.classList.toggle("primary", r.favourite);
    e.currentTarget.innerHTML = favLabel(r.favourite);
    try { await PATCH(`/recipes/${r.id}`, { favourite: r.favourite }); } catch (x) { fail(x); }
  });
  $("#toList").addEventListener("click", (e) => busy(e.currentTarget, async () => {
    const lines = $$("#ings input").filter((x) => x.checked).map((x) => r.ingredients[Number(x.dataset.i)]);
    try { const res = await POST("/shopping/from-recipe", { recipe_id: r.id, servings: base ? servings : null, lines }); shopToast(res); updateBadge(res.items); } catch (x) { fail(x); }
  }));
  $("#toPlan").addEventListener("click", () => openPlanPicker(r, servings));
  $("#shareLinkBtn").addEventListener("click", () => shareRecipeLink(r));
  $("#shareBtn")?.addEventListener("click", (e) => busy(e.currentTarget, async () => {
    try {
      await PATCH(`/recipes/${r.id}`, { shared: !r.shared });
      toast(r.shared ? "Now only your family can see it" : "Shared with every family");
      route();
    } catch (x) { fail(x); }
  }));
  $("#copyBtn")?.addEventListener("click", (e) => busy(e.currentTarget, async () => {
    try { const c = await POST(`/recipes/${r.id}/copy`); toast("Saved a copy you can edit"); location.hash = `#/recipe/${c.id}/edit`; } catch (x) { fail(x); }
  }));
  $("#notesBtn").addEventListener("click", () => openSheet(`<h2>Our notes</h2><div class="sub">${esc(r.title)} · only your family sees these</div>
    <textarea id="notesTxt" autofocus>${esc(r.notes)}</textarea><div class="row" style="margin-top:10px"><button class="btn primary" id="notesSave">Save</button></div>`,
  (root) => $("#notesSave", root).addEventListener("click", async () => {
    try { await PATCH(`/recipes/${r.id}`, { notes: $("#notesTxt", root).value || null }); closeSheet(); renderRecipe(r.id); } catch (x) { fail(x); }
  })));
  $("#del")?.addEventListener("click", async () => {
    if (!(await askConfirm(`Delete “${r.title}”? Planned meals keep their name.`, "Delete"))) return;
    try { await DEL(`/recipes/${r.id}`); location.hash = "#/recipes"; } catch (e) { fail(e); }
  });
}
function openPlanPicker(r, servings) {
  const start = todayIso();
  const days = [...Array(14)].map((_, i) => addDays(start, i));
  let meal = mealsOn().includes("dinner") ? "dinner" : mealsOn()[0];
  openSheet(`<h2>Add to plan</h2><div class="sub">${esc(r.title)} · ${servings} serves</div>
    ${mealsOn().length > 1 ? `<div class="seg" id="mealSeg" style="margin-bottom:10px">${ORDERED_MEALS.filter((m) => mealsOn().includes(m)).map((m) => `<button data-m="${m}" class="${m === meal ? "on" : ""}">${MEAL_LABEL[m]}</button>`).join("")}</div>` : ""}
    <div class="daygrid">${days.slice(0, 7).map((d) => `<button data-d="${d}">${DOW[parse(d).getDay()]}<b>${parse(d).getDate()}</b></button>`).join("")}</div>
    <div class="daygrid" style="margin-top:4px">${days.slice(7).map((d) => `<button data-d="${d}">${DOW[parse(d).getDay()]}<b>${parse(d).getDate()}</b></button>`).join("")}</div>`,
  (root) => {
    $$("#mealSeg button", root).forEach((b) => b.addEventListener("click", () => { meal = b.dataset.m; $$("#mealSeg button", root).forEach((x) => x.classList.toggle("on", x === b)); }));
    $$("[data-d]", root).forEach((b) => b.addEventListener("click", async () => {
      try { await POST("/plan", { date: b.dataset.d, meal, recipe_id: r.id, servings }); closeSheet(); toast(`Added to ${fmtDay(b.dataset.d)}`); } catch (e) { fail(e); }
    }));
  });
}

function renderRecipeForm(r) {
  const isNew = !r.id;
  view.innerHTML = `
    <div class="settings">
      <div class="row" style="margin-bottom:10px"><a class="btn ghost small" href="${isNew ? "#/recipes" : `#/recipe/${r.id}`}">${ic("left")} Back</a></div>
      <h1 style="margin-bottom:16px">${isNew ? "New recipe" : "Edit recipe"}</h1>
      <form id="rf" class="card" style="padding:18px">
        <label class="field"><span>Name</span><input type="text" name="title" required value="${esc(r.title)}"></label>
        <div class="row" style="align-items:flex-start">
          <label class="field" style="flex:1"><span>Serves</span><input type="number" name="servings" min="1" value="${esc(r.servings)}"></label>
          <label class="field" style="flex:1"><span>Prep (min)</span><input type="number" name="prep_mins" min="0" value="${esc(r.prep_mins)}"></label>
          <label class="field" style="flex:1"><span>Cook (min)</span><input type="number" name="cook_mins" min="0" value="${esc(r.cook_mins)}"></label>
        </div>
        <label class="field"><span>Ingredients</span><textarea name="ingredients" style="min-height:180px" placeholder="One per line, e.g.&#10;500g beef mince&#10;1 brown onion, diced">${esc(r.ingredients.join("\n"))}</textarea><small>One per line, quantity first. That's what lets them scale and merge on the shopping list.</small></label>
        <label class="field"><span>Method</span><textarea name="instructions" style="min-height:180px" placeholder="One step per line">${esc(r.instructions.join("\n"))}</textarea></label>
        <label class="field"><span>Tags</span><input type="text" name="tags" value="${esc(r.tags.join(", "))}" placeholder="e.g. italian, quick, kids love it"><small>Comma separated.</small></label>
        <label class="field"><span>Description</span><input type="text" name="description" value="${esc(r.description)}"></label>
        <label class="field"><span>Image link</span><input type="url" name="image_url" value="${esc(r.image_url)}"></label>
        <label class="field"><span>Source link</span><input type="url" name="source_url" value="${esc(r.source_url)}"></label>
        ${isNew || r.family_id === S.user.family_id ? `<label class="check sharecheck"><input type="checkbox" name="shared" ${r.shared ? "checked" : ""}><span><b>Share with other families</b><small>Off: only your family can see this recipe. On: it joins the shared library so every family can use it.</small></span></label>` : ""}
        <label class="field"><span>Our notes</span><small style="margin:0 0 5px">Only your family sees these.</small><textarea name="notes" placeholder="Tweaks, what the kids thought…">${esc(r.notes)}</textarea></label>
        <div class="row"><button class="btn primary" type="submit">Save</button></div>
      </form>
    </div>`;
  $("#rf").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    const num = (k) => (f.get(k) ? Number(f.get(k)) : null);
    const body = {
      ...r,
      title: f.get("title").trim(),
      servings: num("servings"), prep_mins: num("prep_mins"), cook_mins: num("cook_mins"),
      total_mins: (num("prep_mins") || 0) + (num("cook_mins") || 0) || r.total_mins || null,
      ingredients: f.get("ingredients").split("\n").map((s) => s.trim()).filter(Boolean),
      instructions: f.get("instructions").split("\n").map((s) => s.trim()).filter(Boolean),
      tags: f.get("tags").split(",").map((s) => s.trim()).filter(Boolean),
      description: f.get("description") || null, image_url: f.get("image_url") || null, source_url: f.get("source_url") || null, notes: f.get("notes") || null,
    };
    if ($("#rf [name=shared]")) body.shared = !!f.get("shared");
    else delete body.shared;
    try {
      const saved = isNew ? await POST("/recipes", body) : await PUT(`/recipes/${r.id}`, body);
      location.hash = `#/recipe/${saved.id}`;
    } catch (x) { fail(x); }
  });
}

/* ================================================================ SHOPPING */
let showDone = false;
let shopGroup = (() => { try { return localStorage.getItem("shopGroup") || "aisle"; } catch { return "aisle"; } })();
async function renderShopping() {
  view.innerHTML = `
    <div class="shop">
      <div class="pagehead"><h1>Shopping list</h1><div class="spacer"></div>
        ${S.status.ai ? `<button class="btn ai small" id="tidy">${ic("sparkle")} Tidy up</button>` : ""}
        <button class="btn small" id="share">${ic("share")} Share</button>
        <button class="btn icon small" id="more" aria-label="More">${ic("dots")}</button></div>
      <div class="addrow"><input type="text" id="newItem" placeholder="Add an item, e.g. 2L milk"><button class="btn primary" id="addItem">Add</button></div>
      <div class="row" style="margin:-4px 0 12px"><span class="small muted">Group by</span><span class="seg" id="groupSeg"><button data-g="aisle" class="${shopGroup === "aisle" ? "on" : ""}">Aisle</button><button data-g="meal" class="${shopGroup === "meal" ? "on" : ""}">Meal</button></span></div>
      <div id="list"></div>
    </div>`;
  const draw = (data) => {
    S.shop = data;
    updateBadge(data.items);
    const open = data.items.filter((i) => !i.checked), done = data.items.filter((i) => i.checked);
    const groups = {};
    let order;
    if (shopGroup === "meal") {
      // one group per planned meal; an ingredient shared by two meals shows in both
      open.forEach((i) => (i.sources.length ? i.sources : ["Other items"]).forEach((src) => (groups[src] ||= []).push(i)));
      const when = (k) => { const m = k.match(/· \w{3} (\d{1,2}) (\w{3})$/); return m ? `${["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"].indexOf(m[2]).toString().padStart(2, "0")}${m[1].padStart(2, "0")}` : "99"; };
      order = Object.keys(groups).sort((x, y) => (x === "Other items") - (y === "Other items") || when(x).localeCompare(when(y)) || x.localeCompare(y));
    } else {
      open.forEach((i) => (groups[i.category] ||= []).push(i));
      order = [...data.categories, ...Object.keys(groups).filter((c) => !data.categories.includes(c))];
    }
    $("#list").innerHTML = (open.length ? order.filter((c) => groups[c]).map((c) => {
      const [name, day] = c.split(" · ");
      return `<div class="card cat"><div class="cathead"><h3>${shopGroup === "meal" ? `${esc(name)}${day ? ` <span class="catday">${esc(day)}</span>` : ""}` : esc(c)}</h3>
        ${shopGroup === "meal" ? `<button class="btn small ghost" data-tickall="${esc(c)}">${ic("check")} Tick all</button>` : ""}</div>
        ${groups[c].map((i) => itemHtml(i, c)).join("")}</div>`;
    }).join("")
      : `<div class="empty">${ic("cart")}<br>${done.length ? "All done!" : "The list is empty. Add a recipe's ingredients from the Plan or Recipes tab, or type items above."}</div>`)
      + (done.length ? `<div class="row" style="margin:18px 0 8px"><button class="btn ghost small" id="toggleDone">${ic(showDone ? "down" : "right")} In the trolley (${done.length})</button><div class="spacer"></div><button class="btn small" id="clearDone">Clear ticked</button></div>
        ${showDone ? `<div class="card cat">${done.map(itemHtml).join("")}</div>` : ""}` : "");
    $("#toggleDone")?.addEventListener("click", () => { showDone = !showDone; draw(S.shop); });
    $("#clearDone")?.addEventListener("click", async () => draw(await POST("/shopping/clear", {})));
  };
  const itemHtml = (i, group) => {
    const others = shopGroup === "meal" ? i.sources.filter((s) => s !== group) : i.sources;
    const src = shopGroup === "meal" ? (others.length ? `also for ${others.join(", ")} (amount is the total)` : "") : (i.sources.length ? `for ${i.sources.join(", ")}` : "");
    return `<div class="item ${i.checked ? "done" : ""}" data-iid="${i.id}"><span class="box">${i.checked ? ic("check") : ""}</span>
    <span class="it">${esc(convertUnits(i.text))}${src ? `<span class="src">${esc(src)}</span>` : ""}</span>
    <button class="edit" data-edit="${i.id}" aria-label="Edit">${ic("edit")}</button></div>`;
  };
  $("#list").addEventListener("click", async (e) => {
    const ta = e.target.closest("[data-tickall]");
    if (ta) {
      const ids = [...new Set($$(".item", ta.closest(".cat")).map((x) => Number(x.dataset.iid)))];
      let d;
      try { for (const id of ids) d = await PATCH(`/shopping/${id}`, { checked: true }); if (d) draw(d); toast(`Ticked ${ids.length} item${ids.length === 1 ? "" : "s"}`); } catch (x) { fail(x); }
      return;
    }
    const ed = e.target.closest("[data-edit]");
    if (ed) return openItemSheet(S.shop.items.find((i) => i.id === Number(ed.dataset.edit)), draw);
    const it = e.target.closest("[data-iid]");
    if (!it) return;
    const item = S.shop.items.find((i) => i.id === Number(it.dataset.iid));
    item.checked = !item.checked;
    $$(`[data-iid="${item.id}"]`).forEach((el) => { el.classList.toggle("done", item.checked); $(".box", el).innerHTML = item.checked ? ic("check") : ""; });
    try { const d = await PATCH(`/shopping/${item.id}`, { checked: item.checked }); setTimeout(() => draw(d), 350); } catch (x) { fail(x); }
  });
  const add = async () => {
    const v = $("#newItem").value.trim(); if (!v) return;
    $("#newItem").value = "";
    try { draw(await POST("/shopping/item", { text: v })); } catch (x) { fail(x); }
    $("#newItem").focus();
  };
  $("#addItem").addEventListener("click", add);
  $$("#groupSeg button").forEach((b) => b.addEventListener("click", () => {
    shopGroup = b.dataset.g; try { localStorage.setItem("shopGroup", shopGroup); } catch { /* private mode */ }
    $$("#groupSeg button").forEach((x) => x.classList.toggle("on", x === b)); draw(S.shop);
  }));
  $("#newItem").addEventListener("keydown", (e) => e.key === "Enter" && add());
  $("#tidy")?.addEventListener("click", (e) => busy(e.currentTarget, async () => { try { const r = await POST("/shopping/ai-tidy"); draw(r); toast(r.tidied ? `Tidied ${r.tidied} item${r.tidied === 1 ? "" : "s"}` : "Already tidy: nothing to change"); } catch (x) { fail(x); } }, "Tidying…"));
  $("#share").addEventListener("click", () => shareList());
  $("#more").addEventListener("click", () => openSheet(`<h2>Shopping list</h2><div class="actions">
      <button class="btn" id="cAll">${ic("trash")} Clear the whole list</button></div>`, (root) => {
    $("#cAll", root).addEventListener("click", async () => { if (!(await askConfirm("Clear every item on the list?", "Clear list"))) return; draw(await POST("/shopping/clear", { all: true })); closeSheet(); });
  }));
  draw(await GET("/shopping"));
  S.poll = setInterval(async () => { if (!document.hidden && $("#sheetWrap").hidden) { try { draw(await GET("/shopping")); } catch { /* offline */ } } }, 15000);
}
function openItemSheet(i, draw) {
  openSheet(`<h2>Edit item</h2>
    <label class="field"><span>Item</span><input type="text" id="itext" value="${esc(i.text)}"></label>
    <label class="field"><span>Section</span><select id="icat">${[...S.shop.categories, "Drinks", "Household"].filter((v, k, a) => a.indexOf(v) === k).map((c) => `<option ${c === i.category ? "selected" : ""}>${c}</option>`).join("")}</select></label>
    <div class="row"><button class="btn primary" id="isave">Save</button><div class="spacer"></div><button class="btn danger" id="idel">Delete</button></div>`,
  (root) => {
    $("#isave", root).addEventListener("click", async () => {
      try { draw(await PATCH(`/shopping/${i.id}`, { text: $("#itext", root).value, category: $("#icat", root).value })); closeSheet(); } catch (x) { fail(x); }
    });
    $("#idel", root).addEventListener("click", async () => { try { draw(await DEL(`/shopping/${i.id}`)); closeSheet(); } catch (x) { fail(x); } });
  });
}
async function shareList() {
  const items = (S.shop?.items || []).filter((i) => !i.checked);
  const groups = {};
  items.forEach((i) => (groups[i.category] ||= []).push(convertUnits(i.text)));
  const text = Object.entries(groups).map(([c, l]) => `${c}\n${l.map((x) => "• " + x).join("\n")}`).join("\n\n");
  if (navigator.share) { try { await navigator.share({ title: "Shopping list", text }); return; } catch { /* cancelled */ } }
  try { await navigator.clipboard.writeText(text); toast("List copied"); } catch { toast("Couldn't copy"); }
}
function updateBadge(items) {
  const n = (items || []).filter((i) => !i.checked).length;
  const b = $("#shopBadge"); b.hidden = !n; b.textContent = n;
}

/* ================================================================ SETTINGS */
async function renderSettings() {
  const [p, hist] = [S.prefs, await GET("/history?limit=40")];
  const weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  view.innerHTML = `
  <div class="settings">
    <div class="row" style="margin-bottom:4px"><h1>Family settings</h1><div class="spacer"></div><a class="btn small ghost" href="#/help">${ic("book")} User guide</a></div><p class="muted" style="margin:0 0 16px">${esc(S.user.family_name)} · shared by everyone in your family</p>
    <form id="pf">
      <section class="card">
        <h2>Household</h2>
        <label class="field"><span>People to feed</span><input type="number" name="household_size" min="1" value="${esc(p.household_size)}"><small>Default servings when adding meals to the plan and shopping list.</small></label>
        <label class="field"><span>Meals to plan</span><div class="chips" id="mealsChips">${ORDERED_MEALS.map((m) => `<span class="chip ${p.meals.includes(m) ? "on" : ""}" data-m="${m}">${MEAL_LABEL[m]}</span>`).join("")}</div></label>
        <div class="field"><span>Units</span><span class="seg" id="unitSeg">${[["metric", "Metric (g, ml, °C)"], ["imperial", "Imperial (oz, lb, °F)"]].map(([v, l]) => `<button type="button" data-u="${v}" class="${(p.units || "metric") === v ? "on" : ""}">${l}</button>`).join("")}</span><small>Recipes are shown in these units, whichever way they were written. Cups and spoons stay as they are.</small></div>
        <label class="field"><span>Week starts on</span><select name="week_start"><option value="monday" ${p.week_start === "monday" ? "selected" : ""}>Monday</option><option value="sunday" ${p.week_start === "sunday" ? "selected" : ""}>Sunday</option></select></label>
      </section>
      <section class="card">
        <h2>Tastes &amp; needs</h2>
        <p class="small muted" style="margin-top:-6px">Used by the AI suggestions. Plain words are fine.</p>
        <label class="field"><span>Dietary needs</span><input type="text" name="dietary" value="${esc(p.dietary)}" placeholder="e.g. one of the kids is nut-free; no pork"></label>
        <label class="field"><span>We love</span><input type="text" name="likes" value="${esc(p.likes)}" placeholder="e.g. tacos, curries, anything with haloumi"></label>
        <label class="field"><span>We avoid</span><input type="text" name="dislikes" value="${esc(p.dislikes)}" placeholder="e.g. mushrooms, very spicy food, lamb"></label>
        <label class="field"><span>Cuisines we enjoy</span><input type="text" name="cuisines" value="${esc(p.cuisines)}" placeholder="e.g. Italian, Thai, Mexican, Filipino"></label>
        <label class="field"><span>Busy nights</span><div class="chips" id="busyChips">${weekdays.map((d) => `<span class="chip ${p.busy_nights.includes(d) ? "on" : ""}" data-d="${d}">${d.slice(0, 3)}</span>`).join("")}</div><small>Suggestions on these nights stay under the time below.</small></label>
        <label class="field"><span>Max cooking time on busy nights (minutes)</span><input type="number" name="max_weeknight_mins" min="5" value="${esc(p.max_weeknight_mins)}"></label>
        <label class="field"><span>Anything else the AI should know</span><textarea name="notes" placeholder="e.g. we like a fish night, Friday is homemade pizza, try to keep it budget-friendly">${esc(p.notes)}</textarea></label>
      </section>
      <section class="card">
        <h2>Shopping list</h2>
        <label class="field"><span>Pantry staples (never added to the list)</span><textarea name="staples" style="min-height:70px">${esc(p.staples)}</textarea><small>Comma separated. Anything here is skipped when a recipe's ingredients are added.</small></label>
      </section>
      <div class="row" style="margin-bottom:24px"><button class="btn primary" type="submit">Save settings</button></div>
    </form>
    <section class="card">
      <h2>AI</h2>
      ${S.status.ai ? `<p>Connected to Claude (<code>${esc(S.status.model)}</code>).</p>` : `<p>AI features are off. Add <code>ANTHROPIC_API_KEY</code> to the container's environment and restart it to turn on suggestions, AI import and list tidying.</p>`}
    </section>
    <section class="card">
      <h2>Recent meals</h2>
      ${hist.length ? `<ul class="hist">${hist.map((h) => `<li><span class="d">${fmtDay(h.date)}</span><span style="flex:1">${h.recipe_id ? `<a href="#/recipe/${h.recipe_id}">${esc(h.title)}</a>` : esc(h.title)}${h.status === "skipped" ? " <span class='muted'>(skipped)</span>" : ""}</span>${roStars(h.rating)}</li>`).join("")}</ul>` : `<p class="muted">Nothing yet. Past days on the plan show up here and feed into suggestions.</p>`}
    </section>
    <section class="card">
      <h2>Backup</h2>
      <p class="small muted">${S.user.is_admin ? "As admin, the download includes every family's data and the whole recipe library." : "Download your family's plan, shopping list, ratings and the recipes you've added."}</p>
      <a class="btn" href="/api/export" download>${ic("download")} Download backup</a>
      <p class="small muted" style="margin-top:12px">Version ${esc(S.status.version)}</p>
    </section>
  </div>`;
  $$("#mealsChips .chip, #busyChips .chip").forEach((c) => c.addEventListener("click", () => c.classList.toggle("on")));
  $$("#unitSeg button").forEach((b) => b.addEventListener("click", () => $$("#unitSeg button").forEach((x) => x.classList.toggle("on", x === b))));
  $("#pf").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    const body = Object.fromEntries(f.entries());
    body.household_size = Number(body.household_size) || 4;
    body.max_weeknight_mins = Number(body.max_weeknight_mins) || 45;
    body.meals = $$("#mealsChips .chip.on").map((c) => c.dataset.m);
    if (!body.meals.length) body.meals = ["dinner"];
    body.busy_nights = $$("#busyChips .chip.on").map((c) => c.dataset.d);
    body.units = $("#unitSeg button.on")?.dataset.u || "metric";
    try { S.prefs = await PUT("/preferences", body); S.anchor = null; toast("Saved"); } catch (x) { fail(x); }
  });
}

/* ================================================================ sign-in, first-run setup, user menu */
const AUTH_APPS = "Microsoft Authenticator or Google Authenticator";
function lastUsername() { try { return localStorage.getItem("lastUser") || ""; } catch { return ""; } }
function rememberUsername(u) { try { localStorage.setItem("lastUser", u); } catch { /* private mode */ } }

function signedOutShell(on) {
  document.body.classList.toggle("signed-out", on);
  $("#helpBtn")?.classList.toggle("active", on && location.hash.startsWith("#/help"));
  if (on) { closeSheet(); cancelSwap(); clearInterval(S.poll); }
}

function codeInput(id = "code") {
  return `<input type="text" id="${id}" class="codein" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9 ]*" maxlength="7" placeholder="123 456" aria-label="6-digit code" required>`;
}
function bindCodeAutoSubmit(form, id = "code") {
  const el = $("#" + id, form);
  el.addEventListener("input", () => {
    el.value = el.value.replace(/[^0-9]/g, "").slice(0, 6).replace(/^(\d{3})(\d)/, "$1 $2");
    if (el.value.replace(/\s/g, "").length === 6) form.requestSubmit();
  });
}

function showLogin(message) {
  if (/^#\/(help|whats-new)/.test(location.hash)) history.replaceState(null, "", "#/plan");  // the sign-in screen replaces the guide
  signedOutShell(true);
  S.user = null;
  view.innerHTML = `
    <div class="authwrap"><form class="card authcard" id="loginForm" autocomplete="on">
      <div class="authlogo">${ic("pot")}</div>
      <h1>Sign in</h1>
      <p class="muted">Enter your username and the 6-digit code for Meal Planner from your authenticator app.</p>
      ${message ? `<div class="ai-note">${esc(message)}</div>` : ""}
      <label class="field"><span>Username</span><input type="text" id="username" autocomplete="username" autocapitalize="none" spellcheck="false" required value="${esc(lastUsername())}"></label>
      <label class="field"><span>Code</span>${codeInput()}</label>
      <button class="btn primary wide" type="submit">Sign in</button>
      <p class="small muted" style="margin-top:14px">New phone or lost your code? Ask the app admin to reset your authenticator.</p>
      <p class="small" style="margin:6px 0 0"><a href="#/help">How Meal Planner works</a></p>
    </form>
    <a class="card browselink" href="/browse">${ic("book")}<span><b>Browse our recipes</b><span class="small muted">No account needed. See what the families cook.</span></span>${ic("right")}</a></div>`;
  const form = $("#loginForm");
  (lastUsername() ? $("#code") : $("#username")).focus();
  bindCodeAutoSubmit(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = $("button[type=submit]", form);
    const username = $("#username").value.trim();
    await busy(btn, async () => {
      try {
        await POST("/auth/login", { username, code: $("#code").value.replace(/\s/g, "") });
        rememberUsername(username);
        await startApp();
      } catch (x) { $("#code").value = ""; $("#code").focus(); fail(x); }
    }, "Signing in…");
  });
}

function showSetup() {
  signedOutShell(true);
  view.innerHTML = `
    <div class="authwrap"><form class="card authcard" id="setupForm">
      <div class="authlogo">${ic("pot")}</div>
      <h1>Set up Meal Planner</h1>
      <p class="muted">Create the admin account. You'll manage families and users from it.</p>
      <label class="field"><span>Setup code</span><input type="text" id="setupCode" autocapitalize="characters" spellcheck="false" required placeholder="XXXX-XXXX-XXXX">
        <small>Printed in the container's log: in Portainer, open the <b>mealplanner</b> container and choose <b>Logs</b>.</small></label>
      <label class="field"><span>Your name</span><input type="text" id="dname" required placeholder="e.g. Carlo"></label>
      <label class="field"><span>Username</span><input type="text" id="uname" autocapitalize="none" spellcheck="false" required placeholder="e.g. carlo"><small>What you'll type to sign in.</small></label>
      <label class="field"><span>Your family</span><input type="text" id="fname" placeholder="e.g. Espartero family"><small>Creates your family and puts you in it. Leave empty if you'll only manage the app.</small></label>
      <button class="btn primary wide" type="submit">Next: add your authenticator</button>
    </form></div>`;
  $("#setupCode").focus();
  $("#setupForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const setup_code = $("#setupCode").value.trim();
    const username = $("#uname").value.trim();
    await busy($("#setupForm button[type=submit]"), async () => {
      try {
        const en = await POST("/auth/setup", { setup_code, username, display_name: $("#dname").value, family_name: $("#fname").value });
        showEnrolStep(en, setup_code);
      } catch (x) { fail(x); }
    });
  });
}
function enrolHtml(en) {
  return `
    <ol class="enrol">
      <li>Open <b>${AUTH_APPS}</b> on the phone and tap <b>+</b> to add an account (choose "Other account" if asked).</li>
      <li>Scan this QR code:<div class="qr">${en.qr_svg}</div>
        <details><summary>Can't scan? Enter the key instead</summary><p class="small">Account: <b>${esc(en.username)}</b><br>Key: <code class="key">${esc(en.secret)}</code><br>Type: time-based</p></details></li>
      <li>The app shows <b>Meal Planner (${esc(en.username)})</b> with a 6-digit code that changes every 30 seconds.</li>
    </ol>`;
}
function showEnrolStep(en, setupCode) {
  view.innerHTML = `
    <div class="authwrap"><form class="card authcard" id="confirmForm">
      <h1>Add your authenticator</h1>
      ${enrolHtml(en)}
      <label class="field"><span>Enter the code it shows to finish</span>${codeInput()}</label>
      <button class="btn primary wide" type="submit">Finish setup</button>
    </form></div>`;
  const form = $("#confirmForm");
  bindCodeAutoSubmit(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    await busy($("button[type=submit]", form), async () => {
      try {
        await POST("/auth/setup/confirm", { setup_code: setupCode, username: en.username, code: $("#code").value.replace(/\s/g, "") });
        rememberUsername(en.username);
        toast("You're set up. Next, add your family's members from Admin.", 5000);
        await startApp("#/admin");
      } catch (x) { $("#code").value = ""; fail(x); }
    });
  });
}

async function showInvite(token) {
  signedOutShell(true);
  let inv;
  try { inv = await GET(`/invite/${encodeURIComponent(token)}`); }
  catch (e) {
    view.innerHTML = `<div class="authwrap"><div class="card authcard"><div class="authlogo">${ic("pot")}</div><h1>Invite link</h1>
      <p>${esc(e.message)}</p><a class="btn primary wide" href="/">Go to sign in</a></div></div>`;
    return;
  }
  const phone = matchMedia("(pointer:coarse)").matches;
  view.innerHTML = `
    <div class="authwrap"><form class="card authcard" id="inviteForm">
      <div class="authlogo">${ic("pot")}</div>
      <h1>Hi ${esc(inv.display_name)}</h1>
      <p class="muted">You've been invited to Meal Planner${inv.family_name ? ` with <b>${esc(inv.family_name)}</b>` : ""}. You sign in with a code from an authenticator app instead of a password.</p>
      <ol class="enrol">
        <li>Install <b>Microsoft Authenticator</b> or <b>Google Authenticator</b> from your app store, if you don't have one.</li>
        <li>${phone
          ? `Tap this to add Meal Planner to it:<a class="btn primary wide" style="margin:10px 0 6px" href="${esc(inv.uri)}">${ic("plus")} Add to my authenticator app</a>
             <details><summary>Didn't open the app?</summary><p class="small">In the authenticator app tap <b>+</b> → <b>Other account</b> → <b>Enter a setup key</b>. Account: <b>${esc(inv.username)}</b>, key: <code class="key">${esc(inv.secret)}</code>, time-based. Or scan this from another screen:</p><div class="qr">${inv.qr_svg}</div></details>`
          : `In the authenticator app on your phone, tap <b>+</b> and scan this:<div class="qr">${inv.qr_svg}</div>
             <details><summary>Can't scan? Enter the key instead</summary><p class="small">Account: <b>${esc(inv.username)}</b><br>Key: <code class="key">${esc(inv.secret)}</code><br>Type: time-based</p></details>`}</li>
        <li>The app now shows <b>Meal Planner (${esc(inv.username)})</b> with a 6-digit code. Enter it here:</li>
      </ol>
      <label class="field"><span>Code</span>${codeInput()}</label>
      <button class="btn primary wide" type="submit">Finish and sign in</button>
      <p class="small muted" style="margin-top:14px">Next time, sign in with your username <b>${esc(inv.username)}</b> and a fresh code from the app.</p>
    </form></div>`;
  const form = $("#inviteForm");
  bindCodeAutoSubmit(form);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    await busy($("button[type=submit]", form), async () => {
      try {
        await POST(`/invite/${encodeURIComponent(token)}/confirm`, { code: $("#code").value.replace(/\s/g, "") });
        rememberUsername(inv.username);
        history.replaceState(null, "", "/#/plan");
        toast(`Welcome, ${inv.display_name}!`, 4000);
        await startApp("#/plan");
      } catch (x) { $("#code").value = ""; fail(x); }
    }, "Checking…");
  });
}

function renderUserButton() {
  const v = $("#appVersion");
  if (v && S.status?.version) v.textContent = `v${S.status.version}`;
  if (S.status?.version) $("#footVer").textContent = `Meal Planner v${S.status.version}`;
  $("#appFoot").hidden = !S.user;
  const b = $("#userBtn");
  if (!S.user) { b.hidden = true; return; }
  b.hidden = false;
  b.innerHTML = `<span class="avatar">${initial(S.user.display_name)}</span><span class="uname">${esc(S.user.display_name)}</span>`;
  $("#adminTab").hidden = !S.user.is_admin;
}
$("#userBtn").addEventListener("click", () => {
  const u = S.user;
  openSheet(`
    <h2>${esc(u.display_name)}</h2>
    <div class="sub">Signed in as <b>${esc(u.username)}</b>${u.family_name ? ` · ${esc(u.family_name)}` : ""}${u.is_admin ? " · App admin" : ""}</div>
    <p class="small muted" style="margin:0">Meal Planner version ${esc(S.status.version)}</p>
    <div class="actions">
      ${u.is_admin ? `<a class="btn" href="#/admin">${ic("users")} Families &amp; users</a>` : ""}
      ${u.family_id ? `<a class="btn" href="#/settings">${ic("sliders")} Family settings</a>
      <a class="btn" href="#/ai-access">${ic("link")} AI access (MCP)</a>` : ""}
      <a class="btn" href="#/help">${ic("book")} How to use Meal Planner</a>
      <button class="btn" id="reportBtn">${ic("edit")} Report a problem or idea</button>
      ${u.is_admin ? `<a class="btn" href="#/admin/inbox">${ic("check")} Inbox</a>` : ""}
      <button class="btn danger" id="signOut">${ic("undo")} Sign out</button>
    </div>`, (root) => {
    $$("a", root).forEach((a) => a.addEventListener("click", closeSheet));
    $("#reportBtn", root).addEventListener("click", () => openReportSheet());
    $("#signOut", root).addEventListener("click", async () => {
      try { await POST("/auth/logout"); } catch { /* signed out anyway */ }
      showLogin();
    });
  });
});

/* ================================================================ admin: families and users */
async function renderAdmin(tab) {
  if (!S.user?.is_admin) { location.hash = "#/plan"; return; }
  if (tab === "inbox") {
    view.innerHTML = `<div class="settings admin"><div class="pagehead"><h1>Admin</h1></div>${adminTabs("inbox")}<section class="card" id="inboxBox"><div class="finding"><span class="spinner"></span></div></section></div>`;
    await renderInbox($("#inboxBox"));
    return;
  }
  const data = await GET("/admin/overview");
  const famName = (id) => data.families.find((f) => f.id === id)?.name;
  view.innerHTML = `
  <div class="settings admin">
    <div class="pagehead"><h1>Admin</h1></div>${adminTabs("people")}
    ${data.public_url ? "" : `<p class="small muted" style="margin-top:-8px">Invite links use the address you're on now. Set <code>PUBLIC_URL</code> on the stack so they always use your public address.</p>`}
    <section class="card">
      <div class="row" style="margin-bottom:10px"><h2 style="margin:0">Families</h2><div class="spacer"></div><button class="btn small primary" id="newFam">${ic("plus")} New family</button></div>
      <p class="small muted" style="margin-top:0">Each family has its own plan, shopping list, preferences and ratings. Everyone shares the recipe library.</p>
      ${data.families.length ? `<ul class="alist">${data.families.map((f) => `
        <li><div class="ainfo"><b>${esc(f.name)}</b><span class="small muted">${f.members} member${f.members === 1 ? "" : "s"} · ${f.recipes} recipe${f.recipes === 1 ? "" : "s"} added${f.last_planned ? ` · planned up to ${fmtDay(f.last_planned)}` : ""}</span></div>
          <button class="btn small" data-fam="${f.id}">${ic("edit")} Edit</button></li>`).join("")}</ul>` : `<p class="muted">No families yet.</p>`}
    </section>
    <section class="card">
      <div class="row" style="margin-bottom:10px"><h2 style="margin:0">Users</h2><div class="spacer"></div><button class="btn small primary" id="newUser" ${data.families.length ? "" : "disabled title='Create a family first'"}>${ic("plus")} New user</button></div>
      <ul class="alist">${data.users.map((u) => `
        <li><span class="avatar">${initial(u.display_name)}</span>
          <div class="ainfo"><b>${esc(u.display_name)}</b> <span class="small muted">${esc(u.username)}</span>
            <span class="badges">${u.family_name ? `<span class="tag">${esc(u.family_name)}</span>` : `<span class="tag warn">No family</span>`}
            ${u.is_admin ? `<span class="tag dark">Admin</span>` : ""}${!u.active ? `<span class="tag warn">Disabled</span>` : ""}${u.locked ? `<span class="tag warn">Locked</span>` : ""}
            ${u.invite_state === "sent" ? `<span class="tag">Invite sent · expires ${esc(fmtDay(u.invite_expires.slice(0, 10)))}</span>` : u.invite_state === "expired" ? `<span class="tag warn">Invite expired</span>` : !u.totp_enrolled ? `<span class="tag warn">Not signed in yet</span>` : ""}</span>
            <span class="small muted">${u.last_login ? `Last signed in ${ago(u.last_login.slice(0, 10))}` : "Never signed in"}</span></div>
          <button class="btn small" data-user="${u.id}">${ic("edit")} Manage</button></li>`).join("")}</ul>
    </section>
  </div>`;
  const reload = () => renderAdmin().catch(fail);
  $("#newFam").addEventListener("click", () => openFamilySheet(null, reload));
  $$("[data-fam]").forEach((b) => b.addEventListener("click", () => openFamilySheet(data.families.find((f) => f.id === Number(b.dataset.fam)), reload)));
  $("#newUser").addEventListener("click", () => openUserSheet(null, data.families, reload));
  $$("[data-user]").forEach((b) => b.addEventListener("click", () => openUserSheet(data.users.find((u) => u.id === Number(b.dataset.user)), data.families, reload, famName)));
}

function adminTabs(on) {
  const n = Number($("#inboxBadge")?.textContent || 0);
  return `<div class="seg admintabs"><a href="#/admin" class="${on === "people" ? "on" : ""}">Families &amp; users</a><a href="#/admin/inbox" class="${on === "inbox" ? "on" : ""}">Inbox${n && !$("#inboxBadge").hidden ? ` <b class="cnt">${n}</b>` : ""}</a></div>`;
}

function openFamilySheet(f, reload) {
  openSheet(`
    <h2>${f ? "Edit family" : "New family"}</h2>
    <form id="famForm"><label class="field"><span>Family name</span><input type="text" id="famName" required value="${esc(f?.name)}" placeholder="e.g. Nguyen family" autofocus></label>
    <div class="row"><button class="btn primary" type="submit">${f ? "Save" : "Create family"}</button>
    ${f ? `<div class="spacer"></div><button class="btn danger" type="button" id="famDel">${ic("trash")} Delete family</button>` : ""}</div></form>`,
  (root) => {
    $("#famForm", root).addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        if (f) await PATCH(`/admin/families/${f.id}`, { name: $("#famName", root).value });
        else await POST("/admin/families", { name: $("#famName", root).value });
        closeSheet(); toast(f ? "Saved" : "Family created"); reload();
      } catch (x) { fail(x); }
    });
    $("#famDel", root)?.addEventListener("click", async () => {
      if (!(await askConfirm(`Delete ${f.name}? Their meal plan, shopping list and preferences are deleted. Recipes they added stay in the shared library, and their members stay as users without a family.`, "Delete family"))) return;
      try { await DEL(`/admin/families/${f.id}`); toast("Family deleted"); reload(); } catch (x) { fail(x); }
    });
  });
}

function inviteMessage(en, who) {
  return `Hi ${who}, here's your invite to our Meal Planner: ${en.invite.url}\n\nOpen it on your phone. It works once and expires in ${en.invite.hours} hours.`;
}
function showEnrolment(en, who, reload) {
  const inv = en.invite;
  const where = (() => { try { return new URL(inv.url).host; } catch { return ""; } })();
  const local = !inv.public_url_set && /^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(where);
  openSheet(`
    <h2>Add ${esc(who)}</h2>
    <span class="seg" id="enrolSeg" style="margin:6px 0 14px"><button data-v="link" class="on">Send an invite link</button><button data-v="now">Set up now, in person</button></span>
    <div id="enrolLink">
      <p style="margin-top:0">Send ${esc(who)} this link. They open it on their phone, add Meal Planner to their authenticator app and they're in. It works once and expires in ${inv.hours} hours.</p>
      ${local ? `<div class="ai-note warnnote">${ic("ban")}<span>This link uses <b>${esc(where)}</b>, which only works on your home network. Set the <code>PUBLIC_URL</code> variable on the stack (e.g. <code>https://meals.yourdomain</code>) so links work from anywhere.</span></div>` : ""}
      <div class="linkbox"><input type="text" readonly value="${esc(inv.url)}" id="invUrl" aria-label="Invite link"></div>
      <div class="row" style="margin-top:10px">
        ${navigator.share ? `<button class="btn primary" id="invShare">${ic("share")} Share invite</button>` : ""}
        <button class="btn ${navigator.share ? "" : "primary"}" id="invCopy">${ic("copy")} Copy message</button>
        <button class="btn ghost" id="invCopyLink">${ic("link")} Copy link only</button>
      </div>
      <p class="small muted">Anyone with the link can set up ${esc(who)}'s sign-in, so send it straight to them. A new link (Manage → New invite link) cancels this one.</p>
    </div>
    <div id="enrolNow" hidden>
      <p style="margin-top:0">Do this with ${esc(who)}, on their phone.</p>
      ${enrolHtml(en)}
      <p class="small">Then ${esc(who)} signs in with username <b>${esc(en.username)}</b> and the code from the app. The invite link stops working once they've signed in.</p>
    </div>
    <div class="row" style="margin-top:6px"><button class="btn" data-close>Done</button></div>`,
  (root) => {
    $$("#enrolSeg button", root).forEach((b) => b.addEventListener("click", () => {
      $$("#enrolSeg button", root).forEach((x) => x.classList.toggle("on", x === b));
      $("#enrolLink", root).hidden = b.dataset.v !== "link"; $("#enrolNow", root).hidden = b.dataset.v !== "now";
    }));
    const copy = async (text, msg) => { try { await navigator.clipboard.writeText(text); toast(msg); } catch { $("#invUrl", root).select(); toast("Select the link and copy it"); } };
    $("#invShare", root)?.addEventListener("click", async () => { try { await navigator.share({ title: "Meal Planner invite", text: inviteMessage(en, who) }); } catch { /* cancelled */ } });
    $("#invCopy", root).addEventListener("click", () => copy(inviteMessage(en, who), "Message copied — paste it into a text or WhatsApp"));
    $("#invCopyLink", root).addEventListener("click", () => copy(inv.url, "Link copied"));
    $("#invUrl", root).addEventListener("focus", (e) => e.target.select());
  });
  $("#sheetWrap").addEventListener("click", function done(e) { if (e.target.closest("[data-close]")) { $("#sheetWrap").removeEventListener("click", done); reload(); } });
}

function openUserSheet(u, families, reload) {
  const famOptions = (sel) => `<option value="">No family</option>` + families.map((f) => `<option value="${f.id}" ${f.id === sel ? "selected" : ""}>${esc(f.name)}</option>`).join("");
  if (!u) {
    openSheet(`
      <h2>New user</h2>
      <form id="userForm">
        <label class="field"><span>Name</span><input type="text" id="dname" required placeholder="e.g. Samantha" autofocus></label>
        <label class="field"><span>Username</span><input type="text" id="uname" required autocapitalize="none" spellcheck="false" placeholder="e.g. samantha"><small>What they'll type to sign in. Letters, numbers, dots and dashes.</small></label>
        <label class="field"><span>Family</span><select id="ufam">${famOptions(S.user.family_id)}</select></label>
        <label class="check"><input type="checkbox" id="uadmin"> App admin (can manage families and users)</label>
        <div class="row" style="margin-top:14px"><button class="btn primary" type="submit">Create user</button></div>
      </form>`, (root) => {
      $("#dname", root).addEventListener("input", (e) => { const un = $("#uname", root); if (!un.dataset.touched) un.value = e.target.value.toLowerCase().replace(/[^a-z0-9._-]/g, ""); });
      $("#uname", root).addEventListener("input", (e) => (e.target.dataset.touched = "1"));
      $("#userForm", root).addEventListener("submit", async (e) => {
        e.preventDefault();
        const name = $("#dname", root).value.trim();
        try {
          const en = await POST("/admin/users", { username: $("#uname", root).value, display_name: name, family_id: Number($("#ufam", root).value) || null, is_admin: $("#uadmin", root).checked });
          showEnrolment(en, name, reload);
        } catch (x) { fail(x); }
      });
    });
    return;
  }
  const self = u.id === S.user.id;
  openSheet(`
    <h2>${esc(u.display_name)}</h2><div class="sub">Username <b>${esc(u.username)}</b></div>
    <form id="userForm">
      <label class="field"><span>Name</span><input type="text" id="dname" required value="${esc(u.display_name)}"></label>
      <label class="field"><span>Family</span><select id="ufam">${famOptions(u.family_id)}</select></label>
      <label class="check"><input type="checkbox" id="uadmin" ${u.is_admin ? "checked" : ""}> App admin</label>
      <div class="row" style="margin-top:14px"><button class="btn primary" type="submit">Save</button></div>
    </form>
    <div class="actions">
      <button class="btn" id="uReset">${u.totp_enrolled ? ic("undo") + " Reset authenticator (new invite link)" : ic("link") + " New invite link"}</button>
      ${u.locked ? `<button class="btn" id="uUnlock">${ic("check")} Unlock (too many wrong codes)</button>` : ""}
      ${self ? "" : `<button class="btn" id="uActive">${u.active ? ic("ban") + " Disable sign-in" : ic("check") + " Enable sign-in"}</button>
      <button class="btn danger" id="uDel">${ic("trash")} Delete user</button>`}
    </div>`,
  (root) => {
    $("#userForm", root).addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await PATCH(`/admin/users/${u.id}`, { display_name: $("#dname", root).value, family_id: Number($("#ufam", root).value) || null, is_admin: $("#uadmin", root).checked });
        closeSheet(); toast("Saved");
        if (self) { await loadMe(); renderUserButton(); }
        reload();
      } catch (x) { fail(x); }
    });
    $("#uReset", root).addEventListener("click", async () => {
      if (u.totp_enrolled && !(await askConfirm(`Reset ${u.display_name}'s authenticator? Their current code stops working and they're signed out everywhere until they use the new invite link or QR code.`, "Reset"))) return;
      try { const en = await POST(`/admin/users/${u.id}/reset-authenticator`); if (self) toast("Scan the new code now, then sign in again.", 5000); showEnrolment(en, u.display_name, self ? () => showLogin() : reload); } catch (x) { fail(x); }
    });
    $("#uUnlock", root)?.addEventListener("click", async () => { try { await PATCH(`/admin/users/${u.id}`, { unlock: true }); closeSheet(); toast("Unlocked"); reload(); } catch (x) { fail(x); } });
    $("#uActive", root)?.addEventListener("click", async () => { try { await PATCH(`/admin/users/${u.id}`, { active: !u.active }); closeSheet(); toast(u.active ? "Sign-in disabled" : "Sign-in enabled"); reload(); } catch (x) { fail(x); } });
    $("#uDel", root)?.addEventListener("click", async () => {
      if (!(await askConfirm(`Delete ${u.display_name}? Their family's plan and recipes stay.`, "Delete user"))) return;
      try { await DEL(`/admin/users/${u.id}`); toast("User deleted"); reload(); } catch (x) { fail(x); }
    });
  });
}

/* ================================================================ AI access tokens (MCP) */
const mcpUrl = () => S.mcpUrl || `${location.origin}/mcp`;
async function renderAiAccess() {
  const { tokens, mcp_url } = await GET("/tokens");
  S.mcpUrl = mcp_url;
  view.innerHTML = `
  <div class="settings">
    <h1 style="margin-bottom:4px">AI access</h1>
    <p class="muted" style="margin:0 0 16px">Let an AI tool (n8n, Home Assistant, ChatGPT, Claude Desktop and others) use Meal Planner through MCP. It acts as you: it sees and changes ${esc(S.user.family_name)}'s plan, shopping list and preferences, and the shared recipe library.</p>
    <section class="card">
      <h2>Connection details</h2>
      <label class="field"><span>MCP server URL</span><div class="row"><input type="text" readonly value="${esc(mcpUrl())}" id="mcpUrl" style="flex:1"><button class="btn small" data-copy="#mcpUrl">${ic("copy")} Copy</button></div>
        <small>Transport: Streamable HTTP. Authentication: Bearer token (header <code>Authorization: Bearer &lt;token&gt;</code>).</small></label>
    </section>
    <section class="card">
      <div class="row" style="margin-bottom:10px"><h2 style="margin:0">Your tokens</h2><div class="spacer"></div><button class="btn small primary" id="newTok">${ic("plus")} New token</button></div>
      ${tokens.length ? `<ul class="alist">${tokens.map((t) => `
        <li><div class="ainfo"><b>${esc(t.name)}</b><span class="small muted">…${esc(t.hint)} · created ${ago(t.created_at.slice(0, 10))} · ${t.last_used ? `last used ${ago(t.last_used.slice(0, 10))}` : "never used"}</span></div>
          <button class="btn small danger" data-revoke="${t.id}">${ic("trash")} Revoke</button></li>`).join("")}</ul>`
        : `<p class="muted">No tokens yet. Make one for each AI tool, so you can revoke them separately.</p>`}
    </section>
    <section class="card">
      <h2>What the AI can do</h2>
      <p class="small" style="margin-top:0">See and change the meal plan (add, move, swap, remove, mark cooked, rate), search and read recipes, import recipes from links and videos, find recipes online, suggest meals, manage the shopping list, and read or change family preferences. It can't manage users or other families.</p>
    </section>
  </div>`;
  $$("[data-copy]").forEach((b) => b.addEventListener("click", () => copyText($(b.dataset.copy).value)));
  $$("[data-revoke]").forEach((b) => b.addEventListener("click", async () => {
    if (!(await askConfirm("Revoke this token? Any AI tool using it stops working straight away.", "Revoke"))) return;
    try { await DEL(`/tokens/${b.dataset.revoke}`); toast("Token revoked"); renderAiAccess(); } catch (x) { fail(x); }
  }));
  $("#newTok").addEventListener("click", () => openSheet(`
    <h2>New token</h2>
    <form id="tokForm"><label class="field"><span>What's it for?</span><input type="text" id="tokName" required placeholder="e.g. n8n, Home Assistant" autofocus></label>
    <button class="btn primary" type="submit">Create token</button></form>`, (root) => {
    $("#tokForm", root).addEventListener("submit", async (e) => {
      e.preventDefault();
      try { showNewToken(await POST("/tokens", { name: $("#tokName", root).value })); } catch (x) { fail(x); }
    });
  }));
}
async function copyText(text, msg = "Copied") {
  try { await navigator.clipboard.writeText(text); toast(msg); } catch { toast("Select the text and copy it"); }
}
function showNewToken(t) {
  const url = t.mcp_url || mcpUrl();
  const json = JSON.stringify({ mcpServers: { "meal-planner": { type: "http", url, headers: { Authorization: `Bearer ${t.token}` } } } }, null, 2);
  openSheet(`
    <h2>Token for ${esc(t.name)}</h2>
    <div class="ai-note warnnote">${ic("ban")}<span>Copy it now: it's shown only once. Anyone with it can use Meal Planner as you, so keep it out of chats and screenshots.</span></div>
    <label class="field"><span>Token</span><div class="row"><input type="text" readonly id="tokVal" value="${esc(t.token)}" style="flex:1;font-family:monospace"><button class="btn small primary" data-c="#tokVal">${ic("copy")} Copy</button></div></label>
    <label class="field"><span>Server URL</span><div class="row"><input type="text" readonly id="tokUrl" value="${esc(url)}" style="flex:1"><button class="btn small" data-c="#tokUrl">${ic("copy")} Copy</button></div></label>
    <details><summary>Setup examples</summary>
      <p class="small"><b>n8n</b>: add an <b>MCP Client Tool</b> to your AI Agent. Endpoint: the URL above. Server Transport: <b>HTTP Streamable</b>. Authentication: <b>Bearer Auth</b>, with the token.</p>
      <p class="small"><b>Clients configured with JSON</b> (Claude Desktop, Cursor, VS Code and others):</p>
      <pre class="code" id="tokJson">${esc(json)}</pre><button class="btn small" data-c="#tokJson">${ic("copy")} Copy config</button>
    </details>
    <div class="row" style="margin-top:14px"><button class="btn" data-close>Done</button></div>`, (root) => {
    $$("[data-c]", root).forEach((b) => b.addEventListener("click", () => { const el = $(b.dataset.c, root); copyText(el.value ?? el.textContent); }));
  });
  $("#sheetWrap").addEventListener("click", function done(e) { if (e.target.closest("[data-close]")) { $("#sheetWrap").removeEventListener("click", done); renderAiAccess(); } });
}

/* ================================================================ report a problem or idea */
const FB_KIND = { problem: "Something's not working", idea: "Idea or feature request", question: "Question" };
const FB_STATUS = { new: "New", in_progress: "In progress", done: "Done", wont_do: "Won't do" };
const fbStatusTag = (s) => `<span class="tag st-${s}">${FB_STATUS[s] || s}</span>`;

/* shrink a picture in the browser so it uploads quickly (max 1400px, JPEG) */
function shrinkImage(file) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, 1400 / Math.max(img.width, img.height));
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(img.src);
      resolve(c.toDataURL("image/jpeg", 0.8));
    };
    img.onerror = () => reject(new Error("That file isn't a picture we can read."));
    img.src = URL.createObjectURL(file);
  });
}

async function openReportSheet() {
  const where = (location.hash || "#/plan").replace(/^#\/?/, "").split("?")[0] || "plan";
  let shot = null;
  openSheet(`
    <h2>Report a problem or idea</h2>
    <div class="sub">It goes to the app admin. They'll see it, and you can check back here for their reply.</div>
    <form id="fbForm">
      <div class="fbkind" id="fbKind">${[["problem", "ban", "Something's wrong"], ["idea", "sparkle", "Idea"], ["question", "book", "Question"]].map(([k, icon, v], i) => `<button type="button" data-k="${k}" class="${i ? "" : "on"}">${ic(icon)}<span>${v}</span></button>`).join("")}</div>
      <label class="field" style="margin-top:12px"><span>Short title</span><input type="text" id="fbTitle" maxlength="150" required placeholder="e.g. Shopping list didn't add the onions" autofocus></label>
      <label class="field"><span id="fbDetailsLbl">What happened? What did you expect?</span><textarea id="fbDetails" maxlength="5000" placeholder="The more detail the better"></textarea></label>
      <label class="field"><span>Screenshot (optional)</span>
        <span class="row"><label class="btn small" for="fbShot">${ic("plus")} <span id="fbShotLbl">Add a screenshot</span></label><input type="file" id="fbShot" accept="image/*" hidden></span>
        <small>Helps a lot with problems. On a phone, take a screenshot first, then choose it here.</small></label>
      <img id="fbPreview" class="fbpreview" hidden alt="Screenshot preview">
      <p class="small muted">Sent with it: the screen you were on (<b>${esc(where)}</b>), the app version and your device type.</p>
      <button class="btn primary" type="submit">${ic("check")} Send to admin</button>
    </form>
    <div id="fbMine"></div>`, (root) => {
    let kind = "problem";
    $$("#fbKind button", root).forEach((b) => b.addEventListener("click", () => {
      kind = b.dataset.k; $$("#fbKind button", root).forEach((x) => x.classList.toggle("on", x === b));
      $("#fbDetailsLbl", root).textContent = { problem: "What happened? What did you expect?", idea: "What would you like, and how would it help?", question: "What would you like to know?" }[kind];
      $("#fbTitle", root).placeholder = { problem: "e.g. Shopping list didn't add the onions", idea: "e.g. Let me plan school lunches", question: "e.g. How do I change our serves?" }[kind];
    }));
    $("#fbShot", root).addEventListener("change", async (e) => {
      const f = e.target.files[0]; if (!f) { shot = null; $("#fbPreview", root).hidden = true; return; }
      try { shot = await shrinkImage(f); const p = $("#fbPreview", root); p.src = shot; p.hidden = false; $("#fbShotLbl", root).textContent = "Change screenshot"; } catch (x) { shot = null; fail(x); }
    });
    $("#fbForm", root).addEventListener("submit", (e) => {
      e.preventDefault();
      busy($("button[type=submit]", root), async () => {
        try {
          await POST("/feedback", { kind, title: $("#fbTitle", root).value, details: $("#fbDetails", root).value, page: where, screenshot: shot });
          closeSheet(); toast("Thanks, it's been sent to the admin", 4000);
        } catch (x) { fail(x); }
      }, "Sending…");
    });
    GET("/feedback/mine").then(({ items }) => {
      if (!items.length || !root.isConnected) return;
      $("#fbMine", root).innerHTML = `<div class="label" style="margin-top:22px">Your earlier reports</div>
        <ul class="alist">${items.map((f) => `<li><div class="ainfo"><b>${esc(f.title)}</b>
          <span class="small muted">${FB_KIND[f.kind] || f.kind} · ${ago(f.created_at.slice(0, 10))}</span>
          ${f.reply ? `<span class="fbreply">${ic("sparkle")}<span><b>Admin:</b> ${esc(f.reply)}</span></span>` : ""}</div>${fbStatusTag(f.status)}</li>`).join("")}</ul>`;
    }).catch(() => {});
  });
}

/* ---- admin inbox */
let inboxFilter = "open";
async function renderInbox(box) {
  const data = await GET(`/admin/feedback?status=${inboxFilter}`);
  const c = data.counts, open = (c.new || 0) + (c.in_progress || 0);
  box.innerHTML = `
    <div class="row" style="margin-bottom:12px"><span class="seg" id="ibFilter">
      ${[["open", `Open (${open})`], ["done", `Done (${c.done || 0})`], ["wont_do", `Won't do (${c.wont_do || 0})`], ["all", "All"]].map(([k, v]) => `<button data-f="${k}" class="${inboxFilter === k ? "on" : ""}">${v}</button>`).join("")}
    </span></div>
    ${data.items.length ? `<ul class="alist inbox">${data.items.map((f) => `
      <li data-fb="${f.id}" class="${f.status === "new" ? "isnew" : ""}" tabindex="0">
        <span class="fbicon k-${f.kind}">${ic(f.kind === "idea" ? "sparkle" : f.kind === "question" ? "book" : "ban")}</span>
        <div class="ainfo"><b>${esc(f.title)}</b>
          <span class="small muted">${esc(f.user_name)}${f.family_name ? ` · ${esc(f.family_name)}` : ""} · ${ago(f.created_at.slice(0, 10))}${f.has_screenshot ? " · screenshot" : ""}</span>
          ${f.details ? `<span class="small fbsnip">${esc(f.details.slice(0, 140))}${f.details.length > 140 ? "…" : ""}</span>` : ""}</div>
        ${fbStatusTag(f.status)}</li>`).join("")}</ul>`
      : `<div class="empty">${ic("check")}<br>${inboxFilter === "open" ? "Nothing waiting. All caught up!" : "Nothing here."}</div>`}`;
  $$("#ibFilter button", box).forEach((b) => b.addEventListener("click", () => { inboxFilter = b.dataset.f; renderInbox(box).catch(fail); }));
  $$("[data-fb]", box).forEach((li) => li.addEventListener("click", () => openFeedback(data.items.find((f) => f.id === Number(li.dataset.fb)), () => { renderInbox(box).catch(fail); refreshInboxBadge(); })));
}
function openFeedback(f, reload) {
  openSheet(`
    <h2>${esc(f.title)}</h2>
    <div class="sub">${FB_KIND[f.kind] || f.kind} · from <b>${esc(f.user_name)}</b>${f.family_name ? ` (${esc(f.family_name)})` : ""} · ${fmtDay(f.created_at.slice(0, 10))}</div>
    ${f.details ? `<p style="white-space:pre-wrap;margin-top:0">${esc(f.details)}</p>` : `<p class="muted">No details given.</p>`}
    <div id="fbShotBox"></div>
    <p class="small muted">Screen: ${esc(f.page || "unknown")} · app v${esc(f.app_version || "?")}<br>${esc(f.device || "")}</p>
    <div class="label">Status</div>
    <span class="seg" id="fbSt">${Object.entries(FB_STATUS).map(([k, v]) => `<button data-s="${k}" class="${f.status === k ? "on" : ""}">${v}</button>`).join("")}</span>
    <label class="field" style="margin-top:14px"><span>Reply to ${esc(f.user_name)}</span><textarea id="fbReply" placeholder="They'll see this under their report">${esc(f.reply)}</textarea></label>
    <div class="row"><button class="btn primary" id="fbSave">Save</button><div class="spacer"></div><button class="btn ghost danger" id="fbDel">${ic("trash")} Delete</button></div>`,
  (root) => {
    let status = f.status === "new" ? "in_progress" : f.status;  // opening a new report moves it to In progress unless you choose otherwise
    $$("#fbSt button", root).forEach((b) => b.classList.toggle("on", b.dataset.s === status));
    $$("#fbSt button", root).forEach((b) => b.addEventListener("click", () => { status = b.dataset.s; $$("#fbSt button", root).forEach((x) => x.classList.toggle("on", x === b)); }));
    if (f.has_screenshot) GET(`/feedback/${f.id}/screenshot`).then((r) => { if (root.isConnected) $("#fbShotBox", root).innerHTML = `<a href="${esc(r.screenshot)}" target="_blank" rel="noopener"><img class="fbpreview" src="${esc(r.screenshot)}" alt="Screenshot"></a>`; }).catch(() => {});
    $("#fbSave", root).addEventListener("click", async () => {
      try { await PATCH(`/admin/feedback/${f.id}`, { status, reply: $("#fbReply", root).value }); closeSheet(); toast("Saved"); reload(); } catch (x) { fail(x); }
    });
    $("#fbDel", root).addEventListener("click", async () => {
      if (!(await askConfirm(`Delete “${f.title}”?`, "Delete"))) return;
      try { await DEL(`/admin/feedback/${f.id}`); toast("Deleted"); reload(); } catch (x) { fail(x); }
    });
  });
}
async function refreshInboxBadge() {
  const b = $("#inboxBadge");
  if (!b || !S.user?.is_admin) return;
  try { const { new: n } = await GET("/admin/feedback/count"); b.hidden = !n; b.textContent = n; } catch { /* not important */ }
}

/* ================================================================ user guide */
function mdInline(s) {
  return esc(s)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<i>$2</i>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
}
const slug = (t) => t.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
/* a small Markdown reader for the guide: headings, paragraphs, lists, tips and tables */
function mdToHtml(md) {
  const lines = md.replace(/\r/g, "").split("\n");
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const l = lines[i];
    if (!l.trim()) { i++; continue; }
    let m;
    if ((m = l.match(/^(#{1,3}) (.*)/))) { const n = m[1].length; out.push(`<h${n} id="g-${slug(m[2])}">${mdInline(m[2])}</h${n}>`); i++; continue; }
    if ((m = l.match(/^!\[([^\]]*)\]\(([\w./-]+)\)\s*$/))) {
      out.push(`<figure><img src="/static/${esc(m[2])}" alt="${esc(m[1])}" loading="lazy"><figcaption>${mdInline(m[1])}</figcaption></figure>`); i++; continue;
    }
    if (l.startsWith("> ")) { const buf = []; while (i < lines.length && lines[i].startsWith("> ")) buf.push(lines[i++].slice(2)); out.push(`<div class="tip">${ic("sparkle")}<p>${mdInline(buf.join(" "))}</p></div>`); continue; }
    if (l.startsWith("|")) {
      const rows = []; while (i < lines.length && lines[i].startsWith("|")) rows.push(lines[i++]);
      const cells = (r) => r.replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
      const head = cells(rows[0]), body = rows.slice(2).map(cells);
      out.push(`<div class="gtable"><table><thead><tr>${head.map((h) => `<th>${mdInline(h)}</th>`).join("")}</tr></thead><tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${mdInline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
      continue;
    }
    if (/^- /.test(l)) { const buf = []; while (i < lines.length && /^- /.test(lines[i])) buf.push(lines[i++].slice(2)); out.push(`<ul>${buf.map((x) => `<li>${mdInline(x)}</li>`).join("")}</ul>`); continue; }
    if (/^\d+\. /.test(l)) { const buf = []; while (i < lines.length && /^\d+\. /.test(lines[i])) buf.push(lines[i++].replace(/^\d+\. /, "")); out.push(`<ol>${buf.map((x) => `<li>${mdInline(x)}</li>`).join("")}</ol>`); continue; }
    const buf = []; while (i < lines.length && lines[i].trim() && !/^(#|> |\||- |\d+\. |!\[)/.test(lines[i])) buf.push(lines[i++]);
    out.push(`<p>${mdInline(buf.join(" "))}</p>`);
  }
  return out.join("\n");
}
async function renderWhatsNew() {
  let md;
  try { const r = await fetch(`/static/whatsnew.md?v=${S.status?.version || ""}`); if (!r.ok) throw new Error(); md = await r.text(); }
  catch { view.innerHTML = `<div class="empty">Couldn't load what's new. Try again in a moment.</div>`; return; }
  // newest first in the file; the latest 5 versions here, everything before that on "Older versions"
  const SHOW = 5;
  const parts = md.split(/^(?=## )/m);
  const intro = parts.shift();
  const older = location.hash.startsWith("#/whats-new/older");
  const list = older ? parts.slice(SHOW) : parts.slice(0, SHOW);
  const back = older ? `<a class="btn ghost small" href="#/whats-new">${ic("left")} Latest changes</a>`
    : `<a class="btn ghost small" href="${S.user ? "#/plan" : "/"}">${ic("left")} ${S.user ? "Back" : "Back to sign in"}</a>`;
  view.innerHTML = `<div class="guide whatsnew">
    <div class="row" style="margin-bottom:10px">${back}</div>
    <article class="card gbody">
      ${older ? `<h1>Older versions</h1><p>Earlier changes to Meal Planner, newest first.</p>` : mdToHtml(intro)}
      ${list.map(mdToHtml).join("") || `<p class="muted">Nothing older yet.</p>`}
      ${!older && parts.length > SHOW ? `<p class="wn-more"><a class="btn small" href="#/whats-new/older">Older versions (${parts.length - SHOW}) ${ic("right")}</a></p>` : ""}
    </article></div>`;
}

async function renderHelp() {
  let md;
  try { const r = await fetch(`/static/guide.md?v=${S.status?.version || ""}`); if (!r.ok) throw new Error(); md = await r.text(); }
  catch { view.innerHTML = `<div class="empty">Couldn't load the guide. Try again in a moment.</div>`; return; }
  // one block per "##" section (and per "###" inside it), so search can show just the parts that match
  const parts = md.split(/^(?=## )/m);
  const intro = parts.shift();
  const sections = parts.map((p) => {
    const title = p.match(/^## (.*)/)[1];
    const subs = p.split(/^(?=### )/m);
    const head = subs.shift();
    return `<section class="gsec" data-sec="${esc(title)}">${mdToHtml(head)}${subs.map((s) => `<div class="gsub">${mdToHtml(s)}</div>`).join("")}</section>`;
  }).join("");
  const toc = parts.map((p) => p.match(/^## (.*)/)[1]);
  view.innerHTML = `
    <div class="guide">
      ${S.user ? "" : `<div class="row" style="margin-bottom:10px"><a class="btn ghost small" href="/">${ic("left")} Back to sign in</a></div>`}
      ${S.user ? `<div class="card gfeedback"><span>Something not working, or got an idea?</span><button class="btn small" id="helpReport">${ic("edit")} Report a problem or idea</button></div>` : ""}
      <div class="gsearch card"><input type="search" id="gq" placeholder="Search the guide, e.g. shopping list, invite, notes…" aria-label="Search the guide"><span id="gcount" class="small muted"></span></div>
      <nav class="card gtoc" aria-label="Contents" id="gtoc"><b>Contents</b><ol>${toc.map((t) => `<li><a href="#" data-goto="g-${slug(t)}">${esc(t)}</a></li>`).join("")}</ol></nav>
      <article class="card gbody"><div id="gintro">${mdToHtml(intro)}</div>${sections}<p id="gnone" class="muted" hidden>Nothing in the guide matches that. Try another word, like "recipe", "list" or "code".</p></article>
    </div>`;
  const marks = () => $$(".gbody mark").forEach((m) => m.replaceWith(document.createTextNode(m.textContent)));
  const highlight = (root, words) => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const nodes = []; while (walker.nextNode()) nodes.push(walker.currentNode);
    const re = new RegExp(`(${words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
    nodes.forEach((n) => {
      if (!re.test(n.nodeValue) || n.parentNode.closest("mark")) return;
      re.lastIndex = 0;
      const span = document.createElement("span");
      span.innerHTML = esc(n.nodeValue).replace(re, "<mark>$1</mark>");
      n.replaceWith(...span.childNodes);
    });
  };
  const search = () => {
    marks();
    $(".gbody").normalize();
    const q = $("#gq").value.trim().toLowerCase();
    const words = q.split(/\s+/).filter((w) => w.length > 1);
    $("#gtoc").hidden = !!words.length; $("#gintro").hidden = !!words.length;
    let shown = 0;
    $$(".gsec").forEach((sec) => {
      if (!words.length) { sec.hidden = false; $$(".gsub", sec).forEach((x) => (x.hidden = false)); return; }
      const hit = (el) => words.every((w) => el.textContent.toLowerCase().includes(w));
      const subs = $$(".gsub", sec);
      const subHits = subs.filter(hit);
      const headHit = words.every((w) => [...sec.childNodes].filter((n) => !n.classList?.contains("gsub")).map((n) => n.textContent).join(" ").toLowerCase().includes(w));
      sec.hidden = !(headHit || subHits.length);
      subs.forEach((x) => (x.hidden = !(hit(x) || (headHit && !subHits.length))));
      if (!sec.hidden) { shown++; highlight(sec, words); }
    });
    $("#gnone").hidden = !words.length || shown > 0;
    $("#gcount").textContent = words.length ? `${shown} section${shown === 1 ? "" : "s"}` : "";
  };
  $("#gq").addEventListener("input", search);
  $("#helpReport")?.addEventListener("click", () => openReportSheet());
  $$("[data-goto]").forEach((x) => x.addEventListener("click", (e) => { e.preventDefault(); document.getElementById(x.dataset.goto)?.scrollIntoView({ behavior: "smooth", block: "start" }); }));
  try { localStorage.setItem("guideSeen", "1"); } catch { /* private mode */ }
}
function maybeOfferGuide() {
  let seen = false;
  try { seen = !!localStorage.getItem("guideSeen"); } catch { /* private mode */ }
  if (seen || location.hash.startsWith("#/help")) return;
  const b = $("#banner");
  b.innerHTML = `<span>New here? The 5-minute guide shows the best way to use Meal Planner.</span><button id="gOpen">Read it</button><button id="gNo" aria-label="Dismiss">${ic("x")}</button>`;
  b.hidden = false;
  const done = () => { b.hidden = true; try { localStorage.setItem("guideSeen", "1"); } catch { /* private mode */ } };
  $("#gOpen").onclick = () => { done(); location.hash = "#/help"; };
  $("#gNo").onclick = done;
}

/* ================================================================ boot */
async function loadMe() {
  S.user = (await GET("/auth/me")).user;
  return S.user;
}
function noFamilyPage() {
  view.innerHTML = `<div class="empty">${ic("users")}<br><b>Your account isn't in a family yet.</b><br>${S.user.is_admin ? `Add yourself to a family in <a href="#/admin">Families &amp; users</a> to start planning.` : "Ask the app admin to add you to your family."}</div>`;
}
async function startApp(hash) {
  try { await loadMe(); } catch { return showLogin(); }
  signedOutShell(false);
  renderUserButton();
  if (S.user.family_id) {
    S.prefs = await GET("/preferences");
    S.anchor = null; S.mode = null; S.recipes = null;
    GET("/shopping").then((d) => updateBadge(d.items)).catch(() => {});
  } else S.prefs = null;
  const pending = (() => { try { const v = sessionStorage.getItem("pendingShare"); sessionStorage.removeItem("pendingShare"); return v; } catch { return null; } })();
  if (hash) history.replaceState(null, "", hash);
  await route();
  maybeOfferGuide();
  refreshInboxBadge();
  if (pending && S.user.family_id) { location.hash = "#/recipes"; await importUrl(pending); }
}
async function boot() {
  try { S.status = await GET("/status"); renderUserButton(); }
  catch (e) { view.innerHTML = `<div class="empty">Can't reach the server.<br><small>${esc(e.message)}</small></div>`; return; }
  // Android share sheet → /share?url=…&text=…  (kept until signed in)
  if (location.pathname === "/share") {
    const q = new URLSearchParams(location.search);
    const found = [q.get("url"), q.get("text"), q.get("title")].join(" ").match(/https?:\/\/\S+/);
    history.replaceState(null, "", "/#/recipes");
    if (found) { try { sessionStorage.setItem("pendingShare", found[0]); } catch { /* private mode */ } }
    else toast("No link found in what was shared");
  }
  if (location.hash.startsWith("#/help")) { signedOutShell(true); $("#helpBtn").classList.add("active"); await renderHelp(); return; }
  if (location.hash.startsWith("#/whats-new")) { signedOutShell(true); await renderWhatsNew(); return; }
  const inviteMatch = location.pathname.match(/^\/invite\/([A-Za-z0-9_-]+)/);
  if (inviteMatch) return showInvite(inviteMatch[1]);
  if (S.status.needs_setup) return showSetup();
  await startApp();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && S.user && location.hash.startsWith("#/plan") && !drag) refreshPlan().catch(() => {}); });
boot();


// A link anyone can open, no account needed: /r/<id> shows the recipe the public way (no family details).
async function shareRecipeLink(r) {
  if (!r.shared) {
    toast(r.can_edit && r.family_id === S.user.family_id
      ? "Family-only recipes can't be shared by link. Share it with all families first, then try again."
      : "This recipe is family only, so it can't be shared by link.");
    return;
  }
  const url = `${location.origin}/r/${r.id}`;
  if (navigator.share) {
    try { await navigator.share({ title: r.title, url }); return; } catch (e) { if (e.name === "AbortError") return; }
  }
  try { await navigator.clipboard.writeText(url); toast("Link copied. Anyone with it can see this recipe."); }
  catch { window.prompt("Copy this link:", url); }
}
