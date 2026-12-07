// Public recipe browser: the shared library for people who aren't signed in. Read-only, no family details.
const $ = (s, r = document) => r.querySelector(s);
const view = $("#view");
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const mins = (m) => (m ? (m >= 60 ? `${Math.floor(m / 60)}h${m % 60 ? " " + (m % 60) + "m" : ""}` : `${m} min`) : "");
const ICON = {
  left: '<path d="M15 18l-6-6 6-6"/>',
  link: '<path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/>',
  book: '<path d="M2 4h7a3 3 0 0 1 3 3v14a2 2 0 0 0-2-2H2zM22 4h-7a3 3 0 0 0-3 3v14a2 2 0 0 1 2-2h8z"/>',
  share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 13.5l6.8 4M15.4 6.5l-6.8 4"/>',
};
async function shareLink(title, url, btn) {
  if (navigator.share) {
    try { await navigator.share({ title, url }); return; } catch (e) { if (e.name === "AbortError") return; }
  }
  try { await navigator.clipboard.writeText(url); btn.textContent = "Link copied"; }
  catch { window.prompt("Copy this link:", url); }
}
const ic = (n) => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ICON[n]}</svg>`;
const COLOURS = ["#2b6a4a", "#3d5a80", "#9c4f2f", "#6b4e8a", "#8a6d1d", "#2f7a7a"];
const pic = (r) => (r.image_url ? `background-image:url('${esc(r.image_url)}')`
  : `background:${COLOURS[[...r.title].reduce((a, c) => a + c.charCodeAt(0), 0) % COLOURS.length]}`);
const initial = (t) => esc((t.trim()[0] || "?").toUpperCase());

let all = null;
const filter = { q: "", tag: "" };

async function load() {
  if (!all) {
    const res = await fetch("/api/public/recipes");
    if (!res.ok) throw new Error("Couldn't load the recipes. Try again in a moment.");
    all = await res.json();
  }
  return all;
}

async function renderList() {
  document.title = "Recipes · Meal Planner";
  const recipes = await load();
  const counts = {};
  recipes.forEach((r) => r.tags.forEach((t) => { counts[t] = (counts[t] || 0) + 1; }));
  const tags = Object.keys(counts).sort((a, b) => counts[b] - counts[a]).slice(0, 18);
  view.innerHTML = `
    <div class="pagehead"><h1>Recipes</h1><span class="muted">${recipes.length}</span></div>
    <p class="muted" style="margin:-6px 0 14px">The recipes our families cook. <a href="/">Sign in</a> to plan meals and build a shopping list.</p>
    <div class="row" style="margin-bottom:12px">
      <input type="search" id="q" placeholder="Search by name, tag or ingredient" value="${esc(filter.q)}" style="flex:1 1 240px" aria-label="Search recipes">
    </div>
    <div class="chips tagchips" style="margin-bottom:16px">
      <span class="chip ${filter.tag ? "" : "on"}" data-tag="" role="button" tabindex="0">All</span>
      ${tags.map((t) => `<span class="chip ${filter.tag === t ? "on" : ""}" data-tag="${esc(t)}" role="button" tabindex="0">${esc(t)}</span>`).join("")}
    </div>
    <div class="grid" id="grid"></div>`;
  const draw = () => {
    const q = filter.q.trim().toLowerCase();
    const shown = recipes.filter((r) => (!filter.tag || r.tags.includes(filter.tag))
      && (!q || r.title.toLowerCase().includes(q) || r.tags.some((t) => t.includes(q)) || (r.site || "").includes(q)));
    $("#grid").innerHTML = shown.length ? shown.map((r) => `
      <a class="card rcard" href="/r/${r.id}">
        <div class="img" style="${pic(r)}">${r.image_url ? "" : initial(r.title)}</div>
        <div class="body"><div class="t">${esc(r.title)}</div>
          <div class="m">${[mins(r.total_mins), r.servings ? `serves ${r.servings}` : "", r.site].filter(Boolean).map(esc).join(" · ")}</div></div>
      </a>`).join("") : `<div class="empty" style="grid-column:1/-1">${ic("book")}<br>${recipes.length ? "Nothing matches that." : "No recipes yet."}</div>`;
  };
  $("#q").addEventListener("input", (e) => { filter.q = e.target.value; draw(); });
  document.querySelectorAll("[data-tag]").forEach((c) => {
    const pick = () => { filter.tag = c.dataset.tag; document.querySelectorAll("[data-tag]").forEach((x) => x.classList.toggle("on", x === c)); draw(); };
    c.addEventListener("click", pick);
    c.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
  });
  draw();
}

async function renderRecipe(id) {
  const res = await fetch(`/api/public/recipes/${id}`);
  if (!res.ok) {
    view.innerHTML = `<div class="empty">${ic("book")}<br>That recipe isn't in the public library. It may be family only.<br><a href="/browse">See all recipes</a></div>`;
    return;
  }
  const r = await res.json();
  document.title = `${r.title} · Meal Planner`;
  const where = r.site ? (r.is_video ? `Watch the video on ${r.site}` : `See the method on ${r.site}`) : "";
  const ings = r.ingredients.map((l) => (/:\s*$/.test(l) ? `<li class="ing-h">${esc(l.replace(/:\s*$/, ""))}</li>` : `<li><span>${esc(l)}</span></li>`)).join("");
  view.innerHTML = `
    <div class="row" style="margin-bottom:10px"><a class="btn ghost small" href="/browse">${ic("left")} All recipes</a><div class="spacer"></div>
      <button class="btn small" id="shareBtn">${ic("share")} Share</button></div>
    <div class="recipe-hero ${r.image_url ? "" : "noimg"}">
      ${r.image_url ? `<div class="img" style="${pic(r)}"></div>` : ""}
      <div>
        <h1>${esc(r.title)}</h1>
        ${r.source_url ? `<div class="small" style="margin-top:4px"><a href="${esc(r.source_url)}" target="_blank" rel="noopener nofollow">${ic("link")} ${esc(r.site)}</a></div>` : ""}
        <div class="meta">
          ${r.prep_mins ? `<span>Prep ${mins(r.prep_mins)}</span>` : ""}${r.cook_mins ? `<span>Cook ${mins(r.cook_mins)}</span>` : ""}${r.total_mins ? `<span>Total ${mins(r.total_mins)}</span>` : ""}
          ${r.servings ? `<span>Serves ${r.servings}</span>` : ""}
        </div>
        ${r.description ? `<p>${esc(r.description)}</p>` : ""}
        <div class="chips">${r.tags.map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>
        <p class="small muted" style="margin-top:12px"><a href="/#/recipe/${r.id}">Sign in</a> to add this to your meal plan and shopping list.</p>
      </div>
    </div>
    <div class="recipe-cols">
      <div><h2>Ingredients</h2><ul class="ings public">${ings}</ul></div>
      <div><h2>Method</h2>
        ${r.instructions ? `<ol class="steps">${r.instructions.map((s) => `<li>${esc(s)}</li>`).join("") || "<p class='muted'>No steps saved.</p>"}</ol>`
          : `<p>This recipe comes from ${esc(r.site)}, so the method is on their ${r.is_video ? "video" : "page"}.</p>
             <p><a class="btn primary" href="${esc(r.source_url)}" target="_blank" rel="noopener nofollow">${ic("link")} ${esc(where)}</a></p>`}
      </div>
    </div>`;
  $("#shareBtn").addEventListener("click", (e) => shareLink(r.title, `${location.origin}/r/${r.id}`, e.currentTarget));
  window.scrollTo(0, 0);
}

async function route() {
  const m = location.pathname.match(/^\/r\/(\d+)/) || location.hash.match(/^#\/r\/(\d+)/);
  try {
    await (m ? renderRecipe(m[1]) : renderList());
  } catch (e) {
    view.innerHTML = `<div class="empty">${esc(e.message)}</div>`;
  }
}
window.addEventListener("hashchange", route);
route();
