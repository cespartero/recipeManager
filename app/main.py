import json
import logging
import os
import re
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, aisles, auth, db, importer, mcp_server, video
from . import ingredients as ing
from .auth import family_id, me, require_admin

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
for _noisy in ("httpx", "httpcore"):  # one line per web request is too much for the container log
    logging.getLogger(_noisy).setLevel(logging.WARNING)

VERSION = "1.12.0"
STATIC = os.path.join(os.path.dirname(__file__), "static")

DEFAULT_PREFS = {
    "household_size": 4,
    "meals": ["dinner"],
    "week_start": "monday",
    "dietary": "",
    "likes": "",
    "dislikes": "",
    "cuisines": "",
    "busy_nights": [],
    "max_weeknight_mins": 45,
    "units": "metric",
    "staples": "salt, pepper, black pepper, olive oil, vegetable oil, water, sugar, plain flour",
    "notes": "",
}

app = FastAPI(title="Meal Planner", version=VERSION)
# Everything under /api except sign-in needs a signed-in user.
api = APIRouter(prefix="/api", dependencies=[Depends(auth.require_user)])


@app.on_event("startup")
def startup():
    db.init()
    auth.setup_code()  # prints the first-run code to the log on a fresh install
    _tidy_imported_once()
    # sort any ingredients not seen before into supermarket aisles, in the background
    import threading
    threading.Thread(target=aisles.sort_library, daemon=True).start()


def _tidy_imported_once():
    """1.11.1: recipes imported before the tidy-up still carry the site's leftovers ("(, minced)", "Note 2",
    "2 kg / 4 lb"). Clean them once; the tidy only touches those leftovers, so hand edits are kept."""
    if db.get_setting("tidied_imports"):
        return
    changed = 0
    for r in db.all_rows("SELECT id, ingredients, instructions, description FROM recipes WHERE source_url IS NOT NULL"):
        lines = [t for t in (ing.tidy_line(l) for l in r["ingredients"]) if t]
        steps = [t for t in (ing.drop_note_refs(x) for x in r["instructions"]) if t]
        desc = ing.tidy_description(r["description"])
        if (lines, steps, desc) != (r["ingredients"], r["instructions"], r["description"]):
            db.execute("UPDATE recipes SET ingredients = ?, instructions = ?, description = ?, updated_at = ? WHERE id = ?",
                       (db.enc(lines), db.enc(steps), desc, db.now(), r["id"]))
            changed += 1
    db.set_setting("tidied_imports", True)
    logging.getLogger("mealplanner").info("Tidied %d imported recipes", changed)


@app.exception_handler(ai.AIError)
def ai_error(_, e: ai.AIError):
    return JSONResponse({"detail": str(e)}, status_code=502)


@app.exception_handler(importer.ImportError_)
def import_error(_, e):
    return JSONResponse({"detail": str(e)}, status_code=422)


def prefs(fid: int | None = None) -> dict:
    fid = fid or family_id()
    p = dict(DEFAULT_PREFS)
    row = db.one("SELECT preferences FROM families WHERE id = ?", (fid,))
    p.update((row or {}).get("preferences") or {})
    return p


def today() -> str:
    return date.today().isoformat()


# ================================================================ public: status and sign-in

@app.get("/api/status")
def status():
    return {"version": VERSION, "ai": ai.configured(), "model": ai.MODEL, "today": today(),
            "transcribe": video.TRANSCRIBE, "needs_setup": auth.needs_setup()}


# ================================================================ public: recipe browser for people who aren't signed in
# Every recipe in the shared library, with nothing about the families: no names, ratings, notes or plans.
# A recipe imported from a website or video shows its ingredients and a link to the original for the method,
# since the site owns its method, description and wording; a family's own recipe shows in full.

NOINDEX = {"X-Robots-Tag": "noindex, nofollow"}


def _site(url: str | None) -> str | None:
    if not url:
        return None
    from urllib.parse import urlsplit
    return urlsplit(url).netloc.lower().removeprefix("www.").removeprefix("m.") or None


def _public_card(r: dict) -> dict:
    return {"id": r["id"], "title": r["title"], "image_url": r["image_url"], "total_mins": r["total_mins"],
            "servings": r["servings"], "tags": [t for t in (r["tags"] or []) if t != "ai"],
            "site": _site(r["source_url"])}


@app.get("/api/public/recipes")
def public_recipes(response: Response):
    response.headers.update(NOINDEX)
    rows = db.all_rows("SELECT id, title, image_url, total_mins, servings, tags, source_url FROM recipes "
                       "WHERE shared = 1 ORDER BY title COLLATE NOCASE")
    return [_public_card(r) for r in rows]


@app.get("/api/public/recipes/{rid}")
def public_recipe(rid: int, response: Response):
    response.headers.update(NOINDEX)
    r = db.one("SELECT * FROM recipes WHERE id = ? AND shared = 1", (rid,))
    if not r:
        raise HTTPException(404, "That recipe isn't in the public library.")
    out = _public_card(r) | {"prep_mins": r["prep_mins"], "cook_mins": r["cook_mins"],
                             "ingredients": r["ingredients"] or []}
    if r["source_url"]:
        out |= {"source_url": r["source_url"], "is_video": video.is_video_url(r["source_url"])}
    else:  # written by a family: theirs to show
        out |= {"description": r["description"], "instructions": r["instructions"] or []}
    return out


@app.get("/robots.txt")
def robots():
    # share links stay fetchable so chat apps can show a preview; their noindex header keeps them out of search results
    return Response("User-agent: *\nAllow: /r/\nDisallow: /\n", media_type="text/plain")


def _browse_html(meta: str = "") -> HTMLResponse:
    with open(os.path.join(STATIC, "browse.html")) as f:
        html = f.read()
    html = (html.replace('/static/browse.js"', f'/static/browse.js?v={VERSION}"')
                .replace('/static/styles.css"', f'/static/styles.css?v={VERSION}"')
                .replace("<!--meta-->", meta))
    if "<title>" in meta:  # the recipe's own title replaces the default one
        html = html.replace("<title>Recipes · Meal Planner</title>", "", 1)
    return HTMLResponse(html, headers=NOINDEX)


@app.get("/browse")
def browse_page():
    return _browse_html()


@app.get("/r/{rid}")
def shared_recipe_page(rid: int, request: Request):
    """A recipe's share link. The preview tags let Messages, WhatsApp and email show its name and photo."""
    import html as h
    r = db.one("SELECT id, title, image_url, source_url, description, total_mins, servings FROM recipes WHERE id = ? AND shared = 1", (rid,))
    if not r:
        return _browse_html()
    base = (auth.PUBLIC_URL or str(request.base_url)).rstrip("/")
    m = r["total_mins"] or 0
    took = (f"{m // 60}h {m % 60}m" if m % 60 else f"{m // 60}h") if m >= 60 else (f"{m} min" if m else "")
    bits = [b for b in (took, f"serves {r['servings']}" if r["servings"] else "",
                        f"from {_site(r['source_url'])}" if r["source_url"] else "") if b]
    desc = " · ".join(bits) or "A recipe from Meal Planner"
    tags = [("og:type", "article"), ("og:title", r["title"]), ("og:description", desc), ("og:url", f"{base}/r/{r['id']}"),
            ("og:site_name", "Meal Planner")]
    if r["image_url"] and r["image_url"].startswith("http"):
        tags.append(("og:image", r["image_url"]))
    meta = "".join(f'<meta property="{k}" content="{h.escape(str(v), quote=True)}">' for k, v in tags)
    meta += f'<meta name="twitter:card" content="{"summary_large_image" if r["image_url"] else "summary"}">'
    meta += f"<title>{h.escape(r['title'])} · Meal Planner</title>"
    return _browse_html(meta)


class LoginIn(BaseModel):
    username: str
    code: str


@app.post("/api/auth/login")
def login(body: LoginIn, request: Request, response: Response):
    user = auth.verify(body.username, body.code)
    auth.start_session(response, request, user["id"])
    return _me_payload(user["id"])


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    auth.end_session(response, request)
    return {"ok": True}


class SetupStartIn(BaseModel):
    setup_code: str
    username: str
    display_name: str
    family_name: Optional[str] = None


@app.post("/api/auth/setup")
def setup_start(body: SetupStartIn):
    """Fresh install: create the first admin (not active until they confirm a code)."""
    if not auth.needs_setup():
        raise HTTPException(409, "This app is already set up. Sign in instead.")
    if not auth.check_setup_code(body.setup_code):
        raise HTTPException(403, "That setup code isn't right. It's printed in the container's log.")
    username = _clean_username(body.username)
    # start over if a previous attempt was abandoned before confirming
    db.execute("DELETE FROM users WHERE is_admin = 1 AND totp_enrolled = 0")
    if db.one("SELECT id FROM users WHERE username = ?", (username,)):
        raise HTTPException(409, "That username is taken.")
    fid = None
    if body.family_name and body.family_name.strip():
        fid = db.execute("INSERT INTO families(name, created_at) VALUES(?, ?)", (body.family_name.strip(), db.now()))
    uid = db.execute(
        "INSERT INTO users(username, display_name, family_id, is_admin, active, totp_secret, created_at) VALUES(?,?,?,?,?,?,?)",
        (username, body.display_name.strip() or username, fid, 1, 1, auth.new_secret(), db.now()))
    return auth.enrolment(db.one("SELECT * FROM users WHERE id = ?", (uid,)))


class SetupConfirmIn(BaseModel):
    setup_code: str
    username: str
    code: str


@app.post("/api/auth/setup/confirm")
def setup_confirm(body: SetupConfirmIn, request: Request, response: Response):
    if not auth.check_setup_code(body.setup_code):
        raise HTTPException(403, "That setup code isn't right.")
    user = auth.verify(body.username, body.code)
    auth.start_session(response, request, user["id"])
    log = logging.getLogger("mealplanner.auth")
    log.info("Setup complete: %s is the app admin.", user["username"])
    return _me_payload(user["id"])


@app.get("/api/invite/{token}")
def invite_info(token: str):
    """Public: what someone opening their invite link needs to add the authenticator."""
    u = auth.invite_user(token)
    fam = db.one("SELECT name FROM families WHERE id = ?", (u["family_id"],)) if u["family_id"] else None
    return {"display_name": u["display_name"], "family_name": fam["name"] if fam else None, **auth.enrolment(u)}


class InviteConfirmIn(BaseModel):
    code: str


@app.post("/api/invite/{token}/confirm")
def invite_confirm(token: str, body: InviteConfirmIn, request: Request, response: Response):
    u = auth.invite_user(token)
    auth.verify(u["username"], body.code)
    auth.use_invite(token)
    auth.start_session(response, request, u["id"])
    return _me_payload(u["id"])


def _me_payload(uid: int) -> dict:
    u = db.one(auth.USER_SELECT + " WHERE u.id = ?", (uid,))
    return {"user": u}


@api.get("/auth/me")
def whoami():
    return _me_payload(me()["id"])


# ================================================================ preferences (per family)

@api.get("/preferences")
def get_prefs():
    return prefs()


@api.put("/preferences")
def put_prefs(body: dict):
    p = prefs()
    p.update({k: v for k, v in body.items() if k in DEFAULT_PREFS})
    if p.get("units") not in ("metric", "imperial"):
        p["units"] = "metric"
    db.execute("UPDATE families SET preferences = ? WHERE id = ?", (json.dumps(p), family_id()))
    return p


# ================================================================ recipes (shared library, per-family ratings)

class RecipeIn(BaseModel):
    title: str
    source_url: Optional[str] = None
    image_url: Optional[str] = None
    description: Optional[str] = None
    servings: Optional[int] = None
    prep_mins: Optional[int] = None
    cook_mins: Optional[int] = None
    total_mins: Optional[int] = None
    ingredients: list[str] = []
    instructions: list[str] = []
    tags: list[str] = []
    shared: Optional[bool] = None  # None: typed-in recipes start private to the family
    notes: Optional[str] = None
    rating: Optional[int] = None
    favourite: bool = False


SHARED_FIELDS = ["title", "source_url", "image_url", "description", "servings", "prep_mins", "cook_mins",
                 "total_mins", "ingredients", "instructions", "tags"]
FAMILY_FIELDS = ["rating", "favourite", "notes"]

RECIPE_STATS = """
SELECT r.*, rf.rating, COALESCE(rf.favourite, 0) AS favourite, rf.notes,
  af.name AS added_by_family,
  (r.family_id = :fid OR :admin) AS can_edit,
  (SELECT COUNT(*) FROM plan_entries p WHERE p.recipe_id = r.id AND p.family_id = :fid AND p.date <= :today AND p.status != 'skipped') AS times_cooked,
  (SELECT MAX(p.date) FROM plan_entries p WHERE p.recipe_id = r.id AND p.family_id = :fid AND p.date <= :today AND p.status != 'skipped') AS last_cooked,
  (SELECT MIN(p.date) FROM plan_entries p WHERE p.recipe_id = r.id AND p.family_id = :fid AND p.date > :today) AS next_planned
FROM recipes r
LEFT JOIN recipe_family rf ON rf.recipe_id = r.id AND rf.family_id = :fid
LEFT JOIN families af ON af.id = r.family_id
"""
# what a family can see: the shared library, plus its own family-only recipes
VISIBLE = "(r.shared = 1 OR r.family_id = :fid)"


def _date(d: str) -> str:
    """A plan date must be a real YYYY-MM-DD date, or the meal is saved where no week ever shows it."""
    try:
        return date.fromisoformat(str(d).strip()).isoformat()
    except ValueError:
        raise HTTPException(400, f"'{d}' isn't a date. Use the form 2026-12-08.")


TRACKING_PARAMS = re.compile(r"^(utm_.*|fbclid|gclid|igshid|igsh|mc_cid|mc_eid|ref|ref_src|si|s|share|_ga)$", re.I)


def norm_url(url: str) -> str:
    """The same recipe page however the link was shared: no scheme, www, tracking text, fragment or trailing slash."""
    from urllib.parse import parse_qsl, urlencode, urlsplit
    u = urlsplit((url or "").strip())
    host = u.netloc.lower().removeprefix("www.").removeprefix("m.")
    query = urlencode(sorted((k, v) for k, v in parse_qsl(u.query) if not TRACKING_PARAMS.match(k)))
    return f"{host}{u.path.rstrip('/')}" + (f"?{query}" if query else "")


def find_by_url(url: str, fid: int) -> dict | None:
    """A recipe this family can see that came from the same page."""
    from urllib.parse import urlsplit
    path = urlsplit(url.strip()).path.rstrip("/")
    key = norm_url(url)
    like = f"%{path}%" if len(path) > 1 else f"%{urlsplit(url.strip()).netloc.removeprefix('www.')}%"
    for r in db.all_rows(f"SELECT id, source_url FROM recipes r WHERE source_url LIKE :like AND {VISIBLE}", {"like": like, "fid": fid}):
        if norm_url(r["source_url"]) == key:
            return r
    return None


def visible(rid: int) -> dict | None:
    return db.one(f"SELECT r.* FROM recipes r WHERE r.id = :id AND {VISIBLE}", {"id": rid, "fid": me()["family_id"]})


def _stats_params(**extra) -> dict:
    return {"today": today(), "fid": family_id(), "admin": 1 if me()["is_admin"] else 0, **extra}


@api.get("/recipes")
def list_recipes(q: str = "", tag: str = ""):
    rows = db.all_rows(RECIPE_STATS + f" WHERE {VISIBLE} ORDER BY favourite DESC, lower(r.title)", _stats_params())
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in r["title"].lower() or any(ql in t for t in r["tags"]) or any(ql in i.lower() for i in r["ingredients"])]
    if tag:
        rows = [r for r in rows if tag in r["tags"]]
    for r in rows:  # list view doesn't need the full method
        r.pop("instructions", None)
    return rows


@api.get("/tags")
def tags():
    counts = {}
    for r in db.all_rows(f"SELECT tags FROM recipes r WHERE {VISIBLE}", {"fid": me()["family_id"]}):
        for t in r["tags"]:
            counts[t] = counts.get(t, 0) + 1
    return sorted(counts, key=lambda t: (-counts[t], t))


@api.get("/recipes/{rid}")
def get_recipe(rid: int):
    r = db.one(RECIPE_STATS + f" WHERE r.id = :id AND {VISIBLE}", _stats_params(id=rid))
    if not r:
        raise HTTPException(404, "Recipe not found")
    r["aisles"] = aisles.for_lines(r["ingredients"])
    return r


def _save_family_view(rid: int, body: dict):
    """Rating, favourite and notes belong to the signed-in family only."""
    fid = family_id()
    cur = db.one("SELECT * FROM recipe_family WHERE recipe_id = ? AND family_id = ?", (rid, fid)) or {}
    vals = {k: (body[k] if k in body else cur.get(k)) for k in FAMILY_FIELDS}
    db.execute(
        "INSERT INTO recipe_family(recipe_id, family_id, rating, favourite, notes) VALUES(?,?,?,?,?) "
        "ON CONFLICT(recipe_id, family_id) DO UPDATE SET rating = excluded.rating, favourite = excluded.favourite, notes = excluded.notes",
        (rid, fid, vals["rating"], 1 if vals["favourite"] else 0, vals["notes"]))


def _can_edit(rid: int) -> dict:
    r = db.one("SELECT id, family_id FROM recipes WHERE id = ?", (rid,))
    if not r:
        raise HTTPException(404, "Recipe not found")
    if not (me()["is_admin"] or r["family_id"] == me()["family_id"]):
        raise HTTPException(403, "This recipe was added by another family. Save a copy to make your own changes.")
    return r


def _others_use(rid: int) -> bool:
    fid = me()["family_id"]
    return bool(db.one("SELECT 1 FROM plan_entries WHERE recipe_id = ? AND family_id IS NOT ? LIMIT 1", (rid, fid))
                or db.one("SELECT 1 FROM recipe_family WHERE recipe_id = ? AND family_id IS NOT ? AND (rating OR favourite OR notes) LIMIT 1", (rid, fid)))


def _save_recipe(body: dict, rid: int | None = None, shared_default: bool = False) -> dict:
    if rid is not None:
        _can_edit(rid)  # check before anything else
    body = dict(body)
    body["title"] = (body.get("title") or "").strip()
    if not body["title"]:
        raise HTTPException(400, "A recipe needs a name.")
    if body.get("servings") is not None:
        try:
            servings = int(body["servings"])
        except (TypeError, ValueError):
            raise HTTPException(400, "Servings must be a number.")
        if not 1 <= servings <= 100:
            raise HTTPException(400, "Servings must be between 1 and 100.")
        body["servings"] = servings
    data = {k: db.enc(body.get(k)) for k in SHARED_FIELDS}
    if body.get("shared") is not None:
        data["shared"] = 1 if body["shared"] else 0
    elif rid is None:
        data["shared"] = 1 if shared_default else 0
    if rid is not None and data.get("shared") == 0 and get_recipe(rid).get("shared") and _others_use(rid):
        raise HTTPException(409, "Another family already has this recipe on their plan or in their favourites, so it has to stay shared. "
                                 "Use Save a copy to make a version that's only yours.")
    data["tags"] = db.enc([t.strip().lower() for t in (body.get("tags") or []) if t and t.strip()])
    if not data.get("total_mins") and (body.get("prep_mins") or body.get("cook_mins")):
        data["total_mins"] = (body.get("prep_mins") or 0) + (body.get("cook_mins") or 0)
    data["updated_at"] = db.now()
    if rid is None:
        data.update(created_at=db.now(), family_id=me()["family_id"], created_by=me()["id"])
        cols = ",".join(data)
        rid = db.execute(f"INSERT INTO recipes({cols}) VALUES({','.join('?' * len(data))})", tuple(data.values()))
    else:
        _can_edit(rid)
        db.execute(f"UPDATE recipes SET {','.join(k + '=?' for k in data)} WHERE id = ?", (*data.values(), rid))
        db.execute("UPDATE plan_entries SET title = ? WHERE recipe_id = ?", (body["title"], rid))
    if me()["family_id"] and any(body.get(k) for k in FAMILY_FIELDS):
        _save_family_view(rid, body)
    aisles.ensure_later(body.get("ingredients") or [])  # new ingredients get their aisle shortly after
    return get_recipe(rid)


@api.post("/recipes")
def create_recipe(body: RecipeIn):
    family_id()
    return _save_recipe(body.model_dump())


@api.put("/recipes/{rid}")
def update_recipe(rid: int, body: RecipeIn):
    return _save_recipe(body.model_dump(), rid)


@api.patch("/recipes/{rid}")
def patch_recipe(rid: int, body: dict):
    """Rating, favourite and notes can be changed by any family; the recipe itself only by its owners."""
    get_recipe(rid)
    family_part = {k: v for k, v in body.items() if k in FAMILY_FIELDS}
    shared_part = {k: v for k, v in body.items() if k in SHARED_FIELDS or k == "shared"}
    if shared_part:
        _can_edit(rid)  # check before changing anything, so nothing is half-saved
    if family_part:
        _save_family_view(rid, family_part)
    if shared_part:
        r = get_recipe(rid)
        r.update(shared_part)
        if ("prep_mins" in shared_part or "cook_mins" in shared_part) and "total_mins" not in shared_part:
            r["total_mins"] = (r.get("prep_mins") or 0) + (r.get("cook_mins") or 0) or None
        _save_recipe(r, rid)
    return get_recipe(rid)


@api.post("/recipes/{rid}/copy")
def copy_recipe(rid: int):
    r = get_recipe(rid)
    r["title"] = f"{r['title']} (our version)"
    return _save_recipe({**{k: r.get(k) for k in SHARED_FIELDS}, "shared": False})  # a family's own version starts private


@api.delete("/recipes/{rid}")
def delete_recipe(rid: int):
    _can_edit(rid)
    if not me()["is_admin"] and _others_use(rid):
        raise HTTPException(409, "Another family has this recipe on their plan or in their favourites, so it can't be deleted. "
                                 "Make changes in a copy instead, or ask the app admin.")
    db.execute("DELETE FROM recipes WHERE id = ?", (rid,))
    return {"ok": True}


class ImportIn(BaseModel):
    url: Optional[str] = None
    text: Optional[str] = None
    save: bool = True
    plan_entry_id: Optional[int] = None  # also use the imported recipe for this planned meal


def _attach_to_plan(r: dict, entry_id: int | None):
    if entry_id:
        db.execute("UPDATE plan_entries SET recipe_id = ?, title = ?, notes = NULL WHERE id = ? AND family_id = ?",
                   (r["id"], r["title"], entry_id, family_id()))


@api.post("/recipes/import")
def import_recipe(body: ImportIn):
    family_id()
    if body.url:
        url = body.url.strip()
        existing = find_by_url(url, me()["family_id"])
        if existing:
            r = get_recipe(existing["id"])
            _attach_to_plan(r, body.plan_entry_id)
            r["duplicate"] = True
            return r
        data = video.import_video_url(url) if video.is_video_url(url) else importer.import_url(url)
    elif body.text:
        data = importer.from_ai(body.text)
        data["imported_with"] = "AI"
    else:
        raise HTTPException(400, "Give a url or text")
    if not body.save:
        return data
    via = data.pop("imported_with", None)
    if not isinstance(data.get("servings"), int) or not 1 <= data["servings"] <= 100:
        data["servings"] = None  # a site's odd yield ("0", "48 cookies") shouldn't stop the import
    aisles.ensure_lines(data.get("ingredients") or [])  # imported recipes arrive with every ingredient in its aisle
    # recipes from a web page or video join the shared library; pasted text is usually the family's own, so it starts family only
    r = _save_recipe(data, shared_default=bool(body.url))
    _attach_to_plan(r, body.plan_entry_id)
    r["imported_with"] = via
    return r


class FindIn(BaseModel):
    query: str
    description: Optional[str] = None
    count: int = 4


def _preview(hit: dict, fid: int) -> dict | None:
    """Read the recipe data on a found page, so the family can judge it before adding it."""
    url = hit["url"]
    try:
        data = importer.from_structured(importer.fetch(url, timeout=12), url)
    except Exception:
        data = None
    host = url.split("/")[2].removeprefix("www.") if url.count("/") >= 2 else url
    out = {"url": url, "site": hit.get("site") or host, "why": hit.get("why"), "title": hit.get("title") or url, "readable": bool(data)}
    if data:
        items = [l for l in data["ingredients"] if not aisles.is_heading(l)]  # headings like "Sauce:" aren't ingredients
        out.update(title=data["title"], image_url=data.get("image_url"), description=data.get("description"),
                   total_mins=data.get("total_mins"), servings=data.get("servings"),
                   ingredient_count=len(items), ingredients=items[:6])
    existing = find_by_url(url, fid)  # fid passed in: this runs in a worker thread, where the signed-in user isn't visible
    out["library_id"] = existing["id"] if existing else None
    return out


@api.post("/ai/find-recipes")
def find_recipes(body: FindIn):
    """Real recipes from the web for a meal idea, previewed for review. Nothing is saved until they choose one."""
    fid = family_id()
    from concurrent.futures import ThreadPoolExecutor
    hits = ai.find_recipes(body.query.strip(), body.description or "", prefs(), max(2, min(body.count, 6)))
    # one per URL
    uniq = list({h["url"].split("#")[0]: h for h in hits}.values())
    with ThreadPoolExecutor(max_workers=6) as pool:
        previews = [p for p in pool.map(lambda h: _preview(h, fid), uniq) if p]
    previews.sort(key=lambda p: not p["readable"])  # pages with full recipe data first
    return {"query": body.query, "results": previews[:max(2, min(body.count, 6))]}


class GenerateIn(BaseModel):
    title: str
    description: Optional[str] = None
    plan_entry_id: Optional[int] = None


@api.post("/ai/generate-recipe")
def generate_recipe(body: GenerateIn):
    data = ai.generate_recipe(body.title, body.description or "", prefs())
    data["tags"] = list(dict.fromkeys((data.get("tags") or []) + ["ai"]))
    r = _save_recipe(data)
    if body.plan_entry_id:
        db.execute("UPDATE plan_entries SET recipe_id = ?, title = ? WHERE id = ? AND family_id = ?",
                   (r["id"], r["title"], body.plan_entry_id, family_id()))
    return r


# ================================================================ plan (per family)

PLAN_SELECT = """
SELECT p.*, r.image_url, r.total_mins, r.servings AS recipe_servings, r.tags AS tags
FROM plan_entries p LEFT JOIN recipes r ON r.id = p.recipe_id
"""


@api.get("/plan")
def get_plan(start: str, end: str):
    return db.all_rows(PLAN_SELECT + " WHERE p.family_id = ? AND p.date BETWEEN ? AND ? ORDER BY p.date, p.meal, p.position, p.id",
                       (family_id(), start, end))


class PlanIn(BaseModel):
    date: str
    meal: str = "dinner"
    recipe_id: Optional[int] = None
    title: Optional[str] = None
    servings: Optional[int] = None
    notes: Optional[str] = None


def _next_pos(d: str, meal: str) -> int:
    r = db.one("SELECT COALESCE(MAX(position), -1) + 1 AS n FROM plan_entries WHERE family_id = ? AND date = ? AND meal = ?",
               (family_id(), d, meal))
    return r["n"]


def _entry(eid: int) -> dict:
    e = db.one(PLAN_SELECT + " WHERE p.id = ? AND p.family_id = ?", (eid, family_id()))
    if not e:
        raise HTTPException(404, "Plan entry not found")
    return e


@api.post("/plan")
def add_plan(body: PlanIn):
    body.date = _date(body.date)
    title = (body.title or "").strip() or None
    if body.recipe_id:
        r = visible(body.recipe_id)
        if not r:
            raise HTTPException(404, "Recipe not found")
        title = r["title"]
    if not title:
        raise HTTPException(400, "Need a recipe or a title")
    eid = db.execute(
        "INSERT INTO plan_entries(family_id, date, meal, position, recipe_id, title, servings, notes, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (family_id(), body.date, body.meal, _next_pos(body.date, body.meal), body.recipe_id, title, body.servings, body.notes, db.now()),
    )
    return _entry(eid)


@api.patch("/plan/{eid}")
def patch_plan(eid: int, body: dict):
    _entry(eid)
    allowed = {"title", "servings", "notes", "status", "rating", "recipe_id", "date", "meal"}
    upd = {k: v for k, v in body.items() if k in allowed}
    if "date" in upd:
        upd["date"] = _date(upd["date"])
    if "title" in upd and not (upd["title"] or "").strip():
        raise HTTPException(400, "A meal needs a name.")
    if "recipe_id" in upd and upd["recipe_id"]:
        r = visible(upd["recipe_id"])
        if not r:
            raise HTTPException(404, "Recipe not found")
        upd["title"] = r["title"] if r else upd.get("title")
    if upd:
        db.execute(f"UPDATE plan_entries SET {','.join(k + '=?' for k in upd)} WHERE id = ? AND family_id = ?",
                   (*upd.values(), eid, family_id()))
    e = _entry(eid)
    # rating a cooked meal also gives the recipe this family's rating, if it has none yet
    if body.get("rating") and e["recipe_id"]:
        cur = db.one("SELECT rating FROM recipe_family WHERE recipe_id = ? AND family_id = ?", (e["recipe_id"], family_id()))
        if not cur or not cur["rating"]:
            _save_family_view(e["recipe_id"], {"rating": body["rating"]})
    return e


@api.delete("/plan/{eid}")
def delete_plan(eid: int):
    db.execute("DELETE FROM plan_entries WHERE id = ? AND family_id = ?", (eid, family_id()))
    return {"ok": True}


class MoveIn(BaseModel):
    id: int
    date: str
    meal: str
    index: Optional[int] = None  # position within target slot; None = end


@api.post("/plan/move")
def move_plan(body: MoveIn):
    body.date = _date(body.date)
    e = _entry(body.id)
    fid = family_id()
    with db.connect() as c:
        others = [r["id"] for r in c.execute(
            "SELECT id FROM plan_entries WHERE family_id = ? AND date = ? AND meal = ? AND id != ? ORDER BY position, id",
            (fid, body.date, body.meal, body.id)).fetchall()]
        idx = len(others) if body.index is None else max(0, min(body.index, len(others)))
        others.insert(idx, body.id)
        for pos, oid in enumerate(others):
            c.execute("UPDATE plan_entries SET date = ?, meal = ?, position = ? WHERE id = ? AND family_id = ?",
                      (body.date, body.meal, pos, oid, fid))
        if (e["date"], e["meal"]) != (body.date, body.meal):
            old = c.execute("SELECT id FROM plan_entries WHERE family_id = ? AND date = ? AND meal = ? ORDER BY position, id",
                            (fid, e["date"], e["meal"])).fetchall()
            for pos, r in enumerate(old):
                c.execute("UPDATE plan_entries SET position = ? WHERE id = ?", (pos, r["id"]))
    return _entry(body.id)


class SwapIn(BaseModel):
    a: int
    b: int


@api.post("/plan/swap")
def swap_plan(body: SwapIn):
    a, b = _entry(body.a), _entry(body.b)
    with db.connect() as c:
        c.execute("UPDATE plan_entries SET date = ?, meal = ?, position = ? WHERE id = ?", (b["date"], b["meal"], b["position"], a["id"]))
        c.execute("UPDATE plan_entries SET date = ?, meal = ?, position = ? WHERE id = ?", (a["date"], a["meal"], a["position"], b["id"]))
    return {"ok": True}


class SwapDaysIn(BaseModel):
    a: str
    b: str


@api.post("/plan/swap-days")
def swap_days(body: SwapDaysIn):
    body.a, body.b = _date(body.a), _date(body.b)
    fid = family_id()
    with db.connect() as c:
        c.execute("UPDATE plan_entries SET date = '__tmp__' WHERE family_id = ? AND date = ?", (fid, body.a))
        c.execute("UPDATE plan_entries SET date = ? WHERE family_id = ? AND date = ?", (body.a, fid, body.b))
        c.execute("UPDATE plan_entries SET date = ? WHERE family_id = ? AND date = '__tmp__'", (body.b, fid))
        c.execute("UPDATE day_notes SET date = '__tmp__' WHERE family_id = ? AND date = ?", (fid, body.a))
        c.execute("UPDATE day_notes SET date = ? WHERE family_id = ? AND date = ?", (body.a, fid, body.b))
        c.execute("UPDATE day_notes SET date = ? WHERE family_id = ? AND date = '__tmp__'", (body.b, fid))
    return {"ok": True}


class CopyWeekIn(BaseModel):
    from_start: str
    to_start: str


@api.post("/plan/copy-week")
def copy_week(body: CopyWeekIn):
    fid = family_id()
    f = date.fromisoformat(_date(body.from_start))
    t = date.fromisoformat(_date(body.to_start))
    rows = db.all_rows("SELECT * FROM plan_entries WHERE family_id = ? AND date BETWEEN ? AND ?",
                       (fid, f.isoformat(), (f + timedelta(days=6)).isoformat()))
    for r in rows:
        nd = (t + (date.fromisoformat(r["date"]) - f)).isoformat()
        db.execute(
            "INSERT INTO plan_entries(family_id, date, meal, position, recipe_id, title, servings, notes, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (fid, nd, r["meal"], _next_pos(nd, r["meal"]), r["recipe_id"], r["title"], r["servings"], r["notes"], db.now()),
        )
    return {"copied": len(rows)}


@api.get("/day-notes")
def get_day_notes(start: str, end: str):
    rows = db.all_rows("SELECT date, note FROM day_notes WHERE family_id = ? AND date BETWEEN ? AND ?", (family_id(), start, end))
    return {r["date"]: r["note"] for r in rows}


class DayNoteIn(BaseModel):
    note: str = ""


@api.put("/day-notes/{d}")
def put_day_note(d: str, body: DayNoteIn):
    d = _date(d)
    note = body.note.strip()[:200]
    if note:
        db.execute("INSERT INTO day_notes(family_id, date, note) VALUES(?,?,?) "
                   "ON CONFLICT(family_id, date) DO UPDATE SET note = excluded.note", (family_id(), d, note))
    else:
        db.execute("DELETE FROM day_notes WHERE family_id = ? AND date = ?", (family_id(), d))
    return {"date": d, "note": note}


@api.get("/history")
def history(limit: int = 60):
    return db.all_rows(
        "SELECT p.date, p.meal, p.title, p.recipe_id, p.rating, p.status FROM plan_entries p "
        "WHERE p.family_id = ? AND p.date <= ? ORDER BY p.date DESC, p.id DESC LIMIT ?", (family_id(), today(), limit))


# ================================================================ AI suggestions

class SuggestIn(BaseModel):
    start: str
    days: int = 7
    meals: Optional[list[str]] = None
    prompt: str = ""
    mode: str = "mix"  # mix | library | new
    replace_ids: list[int] = []
    options: int = 1
    avoid: list[str] = []  # titles already shown, so "Try again" gives different dishes
    only_slots: Optional[list[str]] = None  # "YYYY-MM-DD|meal": just these slots (the rest were kept)


def _dish_key(title: str) -> str:
    words = re.sub(r"[^a-z ]", " ", (title or "").lower()).split()
    stop = {"and", "with", "the", "a", "of", "in", "easy", "quick", "best", "homemade", "simple", "style", "my", "our", "version"}
    return " ".join(sorted(w.rstrip("s") for w in words if w not in stop))


def _same_dish(a: str, b: str) -> bool:
    ka, kb = _dish_key(a), _dish_key(b)
    if not ka or not kb:
        return False
    if ka == kb:
        return True
    sa, sb = set(ka.split()), set(kb.split())
    small, big = (sa, sb) if len(sa) <= len(sb) else (sb, sa)
    return len(small) >= 2 and small <= big  # "chicken adobo" vs "filipino chicken adobo"


@api.post("/ai/suggest")
def suggest(body: SuggestIn):
    p = prefs()
    meals = body.meals or p["meals"]
    start = date.fromisoformat(body.start)
    end = start + timedelta(days=body.days - 1)
    planned = get_plan(start.isoformat(), end.isoformat())
    filled = {(e["date"], e["meal"]) for e in planned if e["id"] not in body.replace_ids}
    wanted = set(body.only_slots) if body.only_slots else None
    notes = get_day_notes(start.isoformat(), end.isoformat())
    slots = []
    for i in range(body.days):
        d = start + timedelta(days=i)
        for m in meals:
            if (d.isoformat(), m) not in filled and (wanted is None or f"{d.isoformat()}|{m}" in wanted):
                slot = {"date": d.isoformat(), "weekday": d.strftime("%A"), "meal": m}
                if notes.get(d.isoformat()):
                    slot["day_note"] = notes[d.isoformat()]
                slots.append(slot)
    if not slots:
        return {"suggestions": [], "summary": "Every slot in that range already has a meal."}
    recipes = list_recipes()
    by_id = {r["id"]: r for r in recipes}
    lib = [{"id": r["id"], "title": r["title"], "tags": r["tags"], "rating": r["rating"], "fav": r["favourite"] or None,
            "times": r["times_cooked"], "last": r["last_cooked"], "mins": r["total_mins"]} for r in recipes]
    if body.mode == "library" and not lib:
        raise HTTPException(400, "Your recipe library is empty. Import some recipes, or choose Mix or New ideas.")
    hist = [{k: h[k] for k in ("date", "meal", "title", "rating", "status") if h[k]} for h in history(80)]
    around = get_plan((start - timedelta(days=3)).isoformat(), (end + timedelta(days=3)).isoformat())
    around = [{"date": e["date"], "meal": e["meal"], "title": e["title"]} for e in around if e["id"] not in body.replace_ids]
    recent = [h["title"] for h in hist if h.get("date", "") >= (date.fromisoformat(today()) - timedelta(days=14)).isoformat()]
    avoid = list(dict.fromkeys([*body.avoid, *[a["title"] for a in around]]))
    options = max(1, min(body.options, 5))
    per_slot_target = options

    def acceptable(s: dict, taken: list[str]) -> bool:
        title = s.get("title") or ""
        if s.get("recipe_id") not in by_id:
            s["recipe_id"] = None
        if s["recipe_id"]:
            s["title"] = title = by_id[s["recipe_id"]]["title"]
        if body.mode == "new":
            if s["recipe_id"] or any(_same_dish(title, r["title"]) for r in recipes):
                return False
        if body.mode == "library" and not s["recipe_id"]:
            return False
        if any(_same_dish(title, t) for t in taken):  # repeats within this answer, or already shown
            return False
        if not s["recipe_id"] and any(_same_dish(title, t) for t in recent):
            return False
        return True

    chosen: list[dict] = []
    summary = ""
    need = slots
    for attempt in range(3):  # follow-up calls fill only the slots an earlier answer got wrong
        out = ai.suggest(need, p, lib, hist, around, body.prompt, body.mode, options, avoid=avoid + [c["title"] for c in chosen])
        summary = summary or out.get("summary", "")
        slot_keys = {(x["date"], x["meal"]) for x in need}
        for s in out.get("suggestions", []):
            key = (s.get("date"), s.get("meal"))
            if key not in slot_keys:
                continue
            if sum(1 for c in chosen if (c["date"], c["meal"]) == key) >= per_slot_target:
                continue
            if acceptable(s, avoid + [c["title"] for c in chosen]):
                chosen.append(s)
        need = [x for x in slots if sum(1 for c in chosen if (c["date"], c["meal"]) == (x["date"], x["meal"])) < per_slot_target]
        if not need:
            break
    if body.mode == "library" and need:
        # still short: fill from the library directly, best-rated not had recently first
        pool = sorted(recipes, key=lambda r: (-(r["rating"] or 3), r["last_cooked"] or ""))
        for x in need:
            for r in pool:
                s = {"date": x["date"], "meal": x["meal"], "recipe_id": r["id"], "title": r["title"], "reason": "From your library"}
                if acceptable(s, avoid + [c["title"] for c in chosen]):
                    chosen.append(s)
                    break
    order = {(x["date"], x["meal"]): i for i, x in enumerate(slots)}
    chosen.sort(key=lambda c: order.get((c["date"], c["meal"]), 0))
    if not chosen:
        summary = "Couldn't come up with anything new that fits. Try different words, or another mode."
    unfilled = [f"{x['date']}|{x['meal']}" for x in slots
                if sum(1 for c in chosen if (c["date"], c["meal"]) == (x["date"], x["meal"])) < per_slot_target]
    return {"suggestions": chosen, "summary": summary, "unfilled": unfilled}


# ================================================================ shopping list (per family)

def _staples() -> list[str]:
    return [ing.make_key(s) for s in prefs().get("staples", "").split(",") if s.strip()]


def _add_lines(lines: list[str], factor: float, source: str | None, skip_staples=True) -> dict:
    fid = family_id()
    staples = _staples() if skip_staples else []
    added, merged, skipped = 0, 0, []
    with db.connect() as c:
        for line in lines:
            if aisles.is_heading(line):  # blank, or "For the sauce:"
                continue
            p = ing.parse(line)
            if staples and (ing.is_staple(p["key"], staples) or p["key"] in ("salt pepper", "water")):
                skipped.append(p["name"])
                continue
            qty = ing.scale(p["qty"], factor)
            unit = p["unit"]
            row = c.execute(
                "SELECT * FROM shopping_items WHERE family_id = ? AND key = ? AND checked = 0 AND COALESCE(unit,'') = ? ORDER BY id LIMIT 1",
                (fid, p["key"], unit or "")).fetchone()
            if row and (row["qty"] is None) == (qty is None):
                srcs = json.loads(row["sources"])
                if source and source not in srcs:
                    srcs.append(source)
                newq = None if qty is None else (row["qty"] + qty)
                c.execute("UPDATE shopping_items SET qty = ?, sources = ? WHERE id = ?", (newq, json.dumps(srcs), row["id"]))
                merged += 1
            else:
                c.execute(
                    "INSERT INTO shopping_items(family_id, name, key, qty, unit, category, sources, created_at) VALUES(?,?,?,?,?,?,?,?)",
                    (fid, p["name"], p["key"], qty, unit, aisles.lookup(p["name"]), json.dumps([source] if source else []), db.now()))
                added += 1
    return {"added": added, "merged": merged, "skipped": skipped}


def _shop_rows():
    rows = db.all_rows("SELECT * FROM shopping_items WHERE family_id = ?", (family_id(),))
    for r in rows:
        r["text"] = ing.display(ing.buyable(r["qty"], r["unit"]), r["unit"], r["name"])
    order = {c: i for i, c in enumerate(ing.CATEGORY_ORDER)}
    rows.sort(key=lambda r: (r["checked"], order.get(r["category"], 50), r["category"], r["name"].lower()))
    return rows


@api.get("/shopping")
def shopping():
    return {"items": _shop_rows(), "categories": ing.CATEGORY_ORDER}


class ItemIn(BaseModel):
    text: str


@api.post("/shopping/item")
def add_item(body: ItemIn):
    if len(body.text) > 200:
        raise HTTPException(400, "That's too long for a shopping item.")
    res = _add_lines([body.text], 1, None, skip_staples=False)
    aisles.ensure_later([body.text])
    return {**res, **shopping()}


class FromRecipeIn(BaseModel):
    recipe_id: int
    servings: Optional[int] = None
    lines: Optional[list[str]] = None  # subset chosen by the user
    plan_entry_id: Optional[int] = None  # mark this planned meal as added to the list


def _meal_label(title: str, d: str | None) -> str:
    """'Chicken adobo · Sat 6 Dec': which planned meal an item is for."""
    if not d:
        return title
    dt = date.fromisoformat(d)
    return f"{title} · {dt.strftime('%a')} {dt.day} {dt.strftime('%b')}"


def _recipe_to_list(rid: int, servings: int | None, lines: list[str] | None = None, on: str | None = None) -> dict:
    r = visible(rid)
    if not r:
        raise HTTPException(404, "Recipe not found")
    factor = (servings / r["servings"]) if servings and r["servings"] else 1
    return _add_lines(lines if lines is not None else r["ingredients"], factor, _meal_label(r["title"], on))


@api.post("/shopping/from-recipe")
def from_recipe(body: FromRecipeIn):
    entry = _entry(body.plan_entry_id) if body.plan_entry_id else None
    res = _recipe_to_list(body.recipe_id, body.servings, body.lines, on=entry["date"] if entry else None)
    if body.plan_entry_id:
        db.execute("UPDATE plan_entries SET listed_at = ? WHERE id = ? AND family_id = ?", (db.now(), body.plan_entry_id, family_id()))
    return {**res, **shopping()}


class FromPlanIn(BaseModel):
    start: str
    end: str
    ids: Optional[list[int]] = None


@api.post("/shopping/from-plan")
def from_plan(body: FromPlanIn):
    entries = [e for e in get_plan(body.start, body.end) if e["recipe_id"] and (body.ids is None or e["id"] in body.ids)]
    total = {"added": 0, "merged": 0, "skipped": [], "recipes": 0}
    hh = prefs().get("household_size")
    for e in entries:
        res = _recipe_to_list(e["recipe_id"], e["servings"] or hh, on=e["date"])
        db.execute("UPDATE plan_entries SET listed_at = ? WHERE id = ?", (db.now(), e["id"]))
        total["added"] += res["added"]
        total["merged"] += res["merged"]
        total["skipped"] += res["skipped"]
        total["recipes"] += 1
    total["skipped"] = sorted(set(total["skipped"]))
    return {**total, **shopping()}


@api.patch("/shopping/{iid}")
def patch_item(iid: int, body: dict):
    fid = family_id()
    if "text" in body:
        if not str(body["text"]).strip() or len(str(body["text"])) > 200:
            raise HTTPException(400, "A shopping item needs some text, up to 200 characters.")
        p = ing.parse(body["text"])
        db.execute("UPDATE shopping_items SET name=?, key=?, qty=?, unit=? WHERE id=? AND family_id=?",
                   (p["name"], p["key"], p["qty"], p["unit"], iid, fid))
    if "checked" in body:
        db.execute("UPDATE shopping_items SET checked = ? WHERE id = ? AND family_id = ?", (1 if body["checked"] else 0, iid, fid))
    if "category" in body:
        if body["category"] not in ing.CATEGORY_ORDER:
            raise HTTPException(400, "That isn't one of the aisles.")
        db.execute("UPDATE shopping_items SET category = ? WHERE id = ? AND family_id = ?", (body["category"], iid, fid))
        row = db.one("SELECT key FROM shopping_items WHERE id = ? AND family_id = ?", (iid, fid))
        if row:  # remembered for everyone from now on
            aisles.remember(row["key"], body["category"], "user", is_key=True)
    return shopping()


@api.delete("/shopping/{iid}")
def delete_item(iid: int):
    db.execute("DELETE FROM shopping_items WHERE id = ? AND family_id = ?", (iid, family_id()))
    return shopping()


@api.post("/shopping/clear")
def clear_items(body: dict):
    if body.get("all"):
        db.execute("DELETE FROM shopping_items WHERE family_id = ?", (family_id(),))
    else:
        db.execute("DELETE FROM shopping_items WHERE family_id = ? AND checked = 1", (family_id(),))
    return shopping()


@api.post("/shopping/ai-tidy")
def tidy():
    fid = family_id()
    rows = [r for r in _shop_rows() if not r["checked"]]
    if not rows:
        return shopping()
    # just id, aisle and text: which meals an item is for doesn't change how to tidy it, and a shorter list is quicker
    out = ai.tidy_list([{"id": r["id"], "category": r["category"], "text": r["text"]} for r in rows])
    by_id = {r["id"]: r for r in rows}
    seen, learned, changed = set(), [], 0
    with db.connect() as c:
        for item in out.get("changes", []):
            ids = [i for i in item.get("ids", []) if i in by_id and i not in seen]
            text = (item.get("text") or "").strip()
            if not ids or not text:
                continue
            seen.update(ids)
            p = ing.parse(text)
            cat = item.get("category") if item.get("category") in ing.CATEGORY_ORDER else by_id[ids[0]]["category"]
            srcs = list(dict.fromkeys(s for i in ids for s in by_id[i]["sources"]))
            c.execute("UPDATE shopping_items SET name=?, key=?, qty=?, unit=?, category=?, sources=? WHERE id=? AND family_id=?",
                      (p["name"], p["key"], p["qty"], p["unit"], cat, json.dumps(srcs), ids[0], fid))
            learned.append((p["key"], cat))
            for extra in ids[1:]:
                c.execute("DELETE FROM shopping_items WHERE id = ? AND family_id = ?", (extra, fid))
            changed += 1
        for mv in out.get("moves", []):
            i, cat = mv.get("id"), mv.get("category")
            if i in by_id and i not in seen and cat in ing.CATEGORY_ORDER and cat != by_id[i]["category"]:
                c.execute("UPDATE shopping_items SET category = ? WHERE id = ? AND family_id = ?", (cat, i, fid))
                learned.append((by_id[i]["key"], cat))
                changed += 1
    for key, cat in learned:
        aisles.remember(key, cat, "ai", is_key=True)
    return {**shopping(), "tidied": changed}


# ================================================================ admin: families and users

def _clean_username(u: str) -> str:
    u = (u or "").strip().lower()
    if not (2 <= len(u) <= 40) or not all(ch.isalnum() or ch in "._-" for ch in u):
        raise HTTPException(400, "Usernames are 2–40 letters or numbers (dots, dashes and underscores are fine).")
    return u


ADMIN_USERS = """
SELECT u.id, u.username, u.display_name, u.family_id, f.name AS family_name, u.is_admin, u.active,
       u.totp_enrolled, u.last_login, u.created_at, (u.locked_until > :now) AS locked,
       (SELECT MAX(i.expires_at) FROM invites i WHERE i.user_id = u.id AND i.used_at IS NULL) AS invite_expires
FROM users u LEFT JOIN families f ON f.id = u.family_id
"""


@api.get("/admin/overview")
def admin_overview():
    require_admin()
    families = db.all_rows(
        "SELECT f.id, f.name, f.created_at, "
        "(SELECT COUNT(*) FROM users u WHERE u.family_id = f.id) AS members, "
        "(SELECT COUNT(*) FROM recipes r WHERE r.family_id = f.id) AS recipes, "
        "(SELECT MAX(date) FROM plan_entries p WHERE p.family_id = f.id) AS last_planned "
        "FROM families f ORDER BY lower(f.name)")
    users = db.all_rows(ADMIN_USERS + " ORDER BY lower(u.display_name)", {"now": db.now()})
    for u in users:
        u["invite_state"] = None if u["totp_enrolled"] or not u["invite_expires"] else ("sent" if u["invite_expires"] > db.now() else "expired")
    return {"families": families, "users": users, "public_url": auth.PUBLIC_URL or None}


class FamilyIn(BaseModel):
    name: str


@api.post("/admin/families")
def create_family(body: FamilyIn):
    require_admin()
    if not body.name.strip():
        raise HTTPException(400, "Give the family a name.")
    fid = db.execute("INSERT INTO families(name, created_at) VALUES(?, ?)", (body.name.strip(), db.now()))
    return db.one("SELECT id, name FROM families WHERE id = ?", (fid,))


@api.patch("/admin/families/{fid}")
def rename_family(fid: int, body: FamilyIn):
    require_admin()
    db.execute("UPDATE families SET name = ? WHERE id = ?", (body.name.strip(), fid))
    return {"ok": True}


@api.delete("/admin/families/{fid}")
def delete_family(fid: int):
    """Deletes the family's plan, list, preferences and family-only recipes. Its shared recipes stay in the library; members stay, without a family."""
    require_admin()
    db.execute("DELETE FROM recipes WHERE family_id = ? AND shared = 0", (fid,))
    db.execute("DELETE FROM families WHERE id = ?", (fid,))
    return {"ok": True}


class UserIn(BaseModel):
    username: str
    display_name: str
    family_id: Optional[int] = None
    is_admin: bool = False


def _enrol_with_invite(uid: int, request: Request) -> dict:
    u = db.one("SELECT * FROM users WHERE id = ?", (uid,))
    return {**auth.enrolment(u), "display_name": u["display_name"], "invite": auth.create_invite(uid, request)}


@api.post("/admin/users")
def create_user(body: UserIn, request: Request):
    require_admin()
    username = _clean_username(body.username)
    if db.one("SELECT id FROM users WHERE username = ?", (username,)):
        raise HTTPException(409, "That username is taken.")
    if body.family_id and not db.one("SELECT id FROM families WHERE id = ?", (body.family_id,)):
        raise HTTPException(404, "Family not found")
    uid = db.execute(
        "INSERT INTO users(username, display_name, family_id, is_admin, totp_secret, created_at) VALUES(?,?,?,?,?,?)",
        (username, body.display_name.strip() or username, body.family_id, 1 if body.is_admin else 0, auth.new_secret(), db.now()))
    return _enrol_with_invite(uid, request)


def _admins_left_without(uid: int) -> int:
    return db.one("SELECT COUNT(*) AS n FROM users WHERE is_admin = 1 AND active = 1 AND id != ?", (uid,))["n"]


@api.patch("/admin/users/{uid}")
def update_user(uid: int, body: dict):
    require_admin()
    u = db.one("SELECT * FROM users WHERE id = ?", (uid,))
    if not u:
        raise HTTPException(404, "User not found")
    if (body.get("is_admin") is False or body.get("active") is False) and u["is_admin"] and not _admins_left_without(uid):
        raise HTTPException(409, "There must always be at least one active admin.")
    upd = {}
    if "display_name" in body:
        upd["display_name"] = body["display_name"].strip() or u["username"]
    if "family_id" in body:
        upd["family_id"] = body["family_id"] or None
    if "is_admin" in body:
        upd["is_admin"] = 1 if body["is_admin"] else 0
    if "active" in body:
        upd["active"] = 1 if body["active"] else 0
        if not body["active"]:
            auth.end_all_sessions(uid)
    if body.get("unlock"):
        upd.update(failed_attempts=0, locked_until=None)
    if upd:
        db.execute(f"UPDATE users SET {','.join(k + '=?' for k in upd)} WHERE id = ?", (*upd.values(), uid))
    return admin_overview()


@api.post("/admin/users/{uid}/reset-authenticator")
def reset_authenticator(uid: int, request: Request):
    """New secret (the old authenticator entry stops working) and sign the user out everywhere."""
    require_admin()
    if not db.one("SELECT id FROM users WHERE id = ?", (uid,)):
        raise HTTPException(404, "User not found")
    db.execute("UPDATE users SET totp_secret = ?, totp_enrolled = 0, last_step = 0, failed_attempts = 0, locked_until = NULL WHERE id = ?",
               (auth.new_secret(), uid))
    auth.end_all_sessions(uid)
    return _enrol_with_invite(uid, request)


@api.delete("/admin/users/{uid}")
def delete_user(uid: int):
    require_admin()
    if uid == me()["id"]:
        raise HTTPException(409, "You can't delete your own account.")
    u = db.one("SELECT is_admin FROM users WHERE id = ?", (uid,))
    if u and u["is_admin"] and not _admins_left_without(uid):
        raise HTTPException(409, "There must always be at least one active admin.")
    db.execute("DELETE FROM users WHERE id = ?", (uid,))
    return admin_overview()


# ================================================================ AI access tokens (MCP)

@api.get("/tokens")
def list_tokens(request: Request):
    rows = db.all_rows("SELECT id, name, hint, created_at, last_used FROM api_tokens WHERE user_id = ? ORDER BY created_at DESC", (me()["id"],))
    return {"tokens": rows, "mcp_url": f"{auth.base_url(request)}/mcp"}


class TokenIn(BaseModel):
    name: str


@api.post("/tokens")
def create_token(body: TokenIn, request: Request):
    family_id()  # tokens act for a family member
    t = auth.create_token(me()["id"], body.name)
    return {**t, "name": body.name.strip() or "AI tool", "mcp_url": f"{auth.base_url(request)}/mcp"}


@api.delete("/tokens/{tid}")
def revoke_token(tid: int):
    db.execute("DELETE FROM api_tokens WHERE id = ? AND user_id = ?", (tid, me()["id"]))
    return {"ok": True}


# ================================================================ problems and ideas for the admin

FEEDBACK_KINDS = {"problem", "idea", "question"}
FEEDBACK_STATUS = {"new", "in_progress", "done", "wont_do"}


class FeedbackIn(BaseModel):
    kind: str = "problem"
    title: str
    details: Optional[str] = None
    page: Optional[str] = None
    screenshot: Optional[str] = None  # a data: URL of a small image, made in the browser


@api.post("/feedback")
def send_feedback(body: FeedbackIn, request: Request):
    u = me()
    title = body.title.strip()[:150]
    if not title:
        raise HTTPException(400, "Give it a short title.")
    if body.kind not in FEEDBACK_KINDS:
        raise HTTPException(400, "Choose problem, idea or question.")
    shot = body.screenshot
    if shot and not (shot.startswith("data:image/") and len(shot) < 1_500_000):
        raise HTTPException(400, "The screenshot must be an image under about 1 MB.")
    since = (date.fromisoformat(today()) - timedelta(days=1)).isoformat()
    if db.one("SELECT COUNT(*) AS n FROM feedback WHERE user_id = ? AND created_at >= ?", (u["id"], since))["n"] >= 20:
        raise HTTPException(429, "That's a lot of reports in one day. Please try again tomorrow.")
    fid = db.execute(
        "INSERT INTO feedback(user_id, user_name, family_name, kind, title, details, page, app_version, device, screenshot, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (u["id"], u["display_name"], u.get("family_name"), body.kind, title, (body.details or "").strip()[:5000] or None,
         (body.page or "")[:200] or None, VERSION, (request.headers.get("user-agent") or "")[:300], shot, db.now(), db.now()))
    return {"id": fid}


FEEDBACK_LIST = "SELECT id, kind, title, details, page, status, reply, created_at, updated_at, (screenshot IS NOT NULL) AS has_screenshot FROM feedback"


@api.get("/feedback/mine")
def my_feedback():
    return {"items": db.all_rows(FEEDBACK_LIST + " WHERE user_id = ? ORDER BY created_at DESC LIMIT 50", (me()["id"],))}


@api.get("/admin/feedback")
def admin_feedback(status: str = "open"):
    require_admin()
    where = {"open": "status IN ('new', 'in_progress')", "all": "1=1"}.get(status) or ("status = ?" if status in FEEDBACK_STATUS else "1=1")
    params = (status,) if status in FEEDBACK_STATUS else ()
    rows = db.all_rows("SELECT id, user_name, family_name, kind, title, details, page, app_version, device, status, reply, created_at, updated_at, "
                       "(screenshot IS NOT NULL) AS has_screenshot FROM feedback WHERE " + where + " ORDER BY (status = 'new') DESC, created_at DESC LIMIT 300", params)
    counts = {r["status"]: r["n"] for r in db.all_rows("SELECT status, COUNT(*) AS n FROM feedback GROUP BY status")}
    return {"items": rows, "counts": counts}


@api.get("/admin/feedback/count")
def admin_feedback_count():
    require_admin()
    return {"new": db.one("SELECT COUNT(*) AS n FROM feedback WHERE status = 'new'")["n"]}


@api.get("/feedback/{fid}/screenshot")
def feedback_screenshot(fid: int):
    """The screenshot, for the admin or the person who sent it."""
    row = db.one("SELECT user_id, screenshot FROM feedback WHERE id = ?", (fid,))
    if not row or not row["screenshot"] or not (me()["is_admin"] or row["user_id"] == me()["id"]):
        raise HTTPException(404, "No screenshot")
    return {"screenshot": row["screenshot"]}


@api.patch("/admin/feedback/{fid}")
def update_feedback(fid: int, body: dict):
    require_admin()
    upd = {}
    if "status" in body:
        if body["status"] not in FEEDBACK_STATUS:
            raise HTTPException(400, "Unknown status")
        upd["status"] = body["status"]
    if "reply" in body:
        upd["reply"] = (body["reply"] or "").strip()[:3000] or None
    if upd:
        upd["updated_at"] = db.now()
        db.execute(f"UPDATE feedback SET {','.join(k + '=?' for k in upd)} WHERE id = ?", (*upd.values(), fid))
    return {"ok": True}


@api.delete("/admin/feedback/{fid}")
def delete_feedback(fid: int):
    require_admin()
    db.execute("DELETE FROM feedback WHERE id = ?", (fid,))
    return {"ok": True}


# ================================================================ backup

@api.get("/export")
def export():
    """A family's own data, plus the recipes it added. The admin gets everything."""
    if me()["is_admin"]:
        payload = {
            "scope": "everything",
            "families": db.all_rows("SELECT * FROM families"),
            "recipes": db.all_rows("SELECT * FROM recipes"),
            "recipe_family": db.all_rows("SELECT * FROM recipe_family"),
            "plan": db.all_rows("SELECT * FROM plan_entries"),
            "shopping": db.all_rows("SELECT * FROM shopping_items"),
        }
    else:
        fid = family_id()
        payload = {
            "scope": "family",
            "preferences": prefs(),
            "recipes": db.all_rows("SELECT * FROM recipes WHERE family_id = ?", (fid,)),
            "recipe_family": db.all_rows("SELECT * FROM recipe_family WHERE family_id = ?", (fid,)),
            "plan": db.all_rows("SELECT * FROM plan_entries WHERE family_id = ?", (fid,)),
            "shopping": db.all_rows("SELECT * FROM shopping_items WHERE family_id = ?", (fid,)),
        }
    return JSONResponse({"version": VERSION, "exported": db.now(), **payload},
                        headers={"Content-Disposition": f'attachment; filename="mealplanner-backup-{today()}.json"'})


app.include_router(api)


# ================================================================ MCP endpoint for AI tools

def _mcp_auth(request: Request) -> dict:
    header = request.headers.get("authorization") or ""
    token = header[7:] if header.lower().startswith("bearer ") else request.headers.get("x-api-key", "")
    user = auth.user_from_token(token)
    if not user:
        raise HTTPException(401, "Use a personal access token from the app (your name → AI access) as 'Authorization: Bearer mpat_…'.",
                            headers={"WWW-Authenticate": 'Bearer realm="meal-planner"'})
    if not user["family_id"]:
        raise HTTPException(403, "This account isn't in a family yet.")
    return user


def _origin_ok(request: Request) -> bool:
    """Browsers send Origin; only allow our own site, to stop other web pages driving the API (DNS rebinding)."""
    origin = request.headers.get("origin")
    if not origin:
        return True
    host = origin.split("://", 1)[-1].split("/", 1)[0]
    allowed = {request.headers.get("host", ""), auth.PUBLIC_URL.split("://", 1)[-1].split("/", 1)[0]}
    return host in allowed


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    from starlette.concurrency import run_in_threadpool
    if not _origin_ok(request):
        return JSONResponse({"error": "Origin not allowed"}, status_code=403)
    user = _mcp_auth(request)
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(mcp_server._err(None, -32700, "Parse error"), status_code=400)
    auth.set_current(user)  # copied into the worker thread with the rest of the context

    def run():
        if isinstance(body, list):
            out = [r for r in (mcp_server.handle_message(m) for m in body) if r is not None]
            return out or None
        return mcp_server.handle_message(body)

    result = await run_in_threadpool(run)
    if result is None:
        return Response(status_code=202)  # notifications only
    headers = {}
    if isinstance(body, dict) and body.get("method") == "initialize" and "result" in result:
        headers["Mcp-Protocol-Version"] = result["result"]["protocolVersion"]
    return JSONResponse(result, headers=headers)


@app.get("/mcp")
@app.delete("/mcp")
def mcp_no_stream():
    """This server doesn't push messages or keep sessions; clients just POST."""
    return Response(status_code=405, headers={"Allow": "POST"})


# ================================================================ front end

app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.middleware("http")
async def no_stale_front_end(request: Request, call_next):
    """After an update, browsers must check for new app files instead of reusing old copies."""
    response = await call_next(request)
    if request.url.path.startswith("/static/") or not request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-cache")
    return response


def _index_html() -> str:
    # versioned asset links, so an update always loads the new script and styles
    with open(os.path.join(STATIC, "index.html")) as f:
        html = f.read()
    return (html.replace('/static/app.js"', f'/static/app.js?v={VERSION}"')
                .replace('/static/styles.css"', f'/static/styles.css?v={VERSION}"'))


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(os.path.join(STATIC, "manifest.webmanifest"), media_type="application/manifest+json")


@app.get("/sw.js")
def sw():
    return FileResponse(os.path.join(STATIC, "sw.js"), media_type="application/javascript")


@app.get("/{path:path}")
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "Not found")
    return HTMLResponse(_index_html())
