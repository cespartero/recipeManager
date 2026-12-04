import json
import os
from datetime import date, timedelta
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, db, importer, video
from . import ingredients as ing

VERSION = "1.0.0"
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
    "staples": "salt, pepper, black pepper, olive oil, vegetable oil, water, sugar, plain flour",
    "notes": "",
}

app = FastAPI(title="Meal Planner", version=VERSION)


@app.on_event("startup")
def startup():
    db.init()


@app.exception_handler(ai.AIError)
def ai_error(_, e: ai.AIError):
    return JSONResponse({"detail": str(e)}, status_code=502)


@app.exception_handler(importer.ImportError_)
def import_error(_, e):
    return JSONResponse({"detail": str(e)}, status_code=422)


def prefs() -> dict:
    p = dict(DEFAULT_PREFS)
    p.update(db.get_setting("preferences", {}) or {})
    return p


def today() -> str:
    return date.today().isoformat()


# ---------------------------------------------------------------- status

@app.get("/api/status")
def status():
    return {"version": VERSION, "ai": ai.configured(), "model": ai.MODEL, "today": today(), "transcribe": video.TRANSCRIBE}


# ---------------------------------------------------------------- preferences

@app.get("/api/preferences")
def get_prefs():
    return prefs()


@app.put("/api/preferences")
def put_prefs(body: dict):
    p = prefs()
    p.update({k: v for k, v in body.items() if k in DEFAULT_PREFS})
    db.set_setting("preferences", p)
    return p


# ---------------------------------------------------------------- recipes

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
    notes: Optional[str] = None
    rating: Optional[int] = None
    favourite: bool = False


RECIPE_STATS = """
SELECT r.*,
  (SELECT COUNT(*) FROM plan_entries p WHERE p.recipe_id = r.id AND p.date <= :today AND p.status != 'skipped') AS times_cooked,
  (SELECT MAX(p.date) FROM plan_entries p WHERE p.recipe_id = r.id AND p.date <= :today AND p.status != 'skipped') AS last_cooked,
  (SELECT MIN(p.date) FROM plan_entries p WHERE p.recipe_id = r.id AND p.date > :today) AS next_planned
FROM recipes r
"""


@app.get("/api/recipes")
def list_recipes(q: str = "", tag: str = ""):
    rows = db.all_rows(RECIPE_STATS + " ORDER BY r.favourite DESC, lower(r.title)", {"today": today()})
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in r["title"].lower() or any(ql in t for t in r["tags"]) or any(ql in i.lower() for i in r["ingredients"])]
    if tag:
        rows = [r for r in rows if tag in r["tags"]]
    for r in rows:  # list view doesn't need the full method
        r.pop("instructions", None)
    return rows


@app.get("/api/tags")
def tags():
    counts = {}
    for r in db.all_rows("SELECT tags FROM recipes"):
        for t in r["tags"]:
            counts[t] = counts.get(t, 0) + 1
    return sorted(counts, key=lambda t: (-counts[t], t))


@app.get("/api/recipes/{rid}")
def get_recipe(rid: int):
    r = db.one(RECIPE_STATS + " WHERE r.id = :id", {"today": today(), "id": rid})
    if not r:
        raise HTTPException(404, "Recipe not found")
    return r


def _save_recipe(body: dict, rid: int | None = None) -> dict:
    fields = list(RecipeIn.model_fields)
    data = {k: db.enc(body.get(k)) for k in fields}
    data["tags"] = db.enc([t.strip().lower() for t in (body.get("tags") or []) if t and t.strip()])
    data["favourite"] = 1 if body.get("favourite") else 0
    if not data.get("total_mins") and (body.get("prep_mins") or body.get("cook_mins")):
        data["total_mins"] = (body.get("prep_mins") or 0) + (body.get("cook_mins") or 0)
    data["updated_at"] = db.now()
    if rid is None:
        data["created_at"] = db.now()
        cols = ",".join(data)
        rid = db.execute(f"INSERT INTO recipes({cols}) VALUES({','.join('?' * len(data))})", tuple(data.values()))
    else:
        if not db.one("SELECT id FROM recipes WHERE id = ?", (rid,)):
            raise HTTPException(404, "Recipe not found")
        db.execute(f"UPDATE recipes SET {','.join(k + '=?' for k in data)} WHERE id = ?", (*data.values(), rid))
        db.execute("UPDATE plan_entries SET title = ? WHERE recipe_id = ?", (body["title"], rid))
    return get_recipe(rid)


@app.post("/api/recipes")
def create_recipe(body: RecipeIn):
    return _save_recipe(body.model_dump())


@app.put("/api/recipes/{rid}")
def update_recipe(rid: int, body: RecipeIn):
    return _save_recipe(body.model_dump(), rid)


@app.patch("/api/recipes/{rid}")
def patch_recipe(rid: int, body: dict):
    r = get_recipe(rid)
    r.update({k: v for k, v in body.items() if k in RecipeIn.model_fields})
    return _save_recipe(r, rid)


@app.delete("/api/recipes/{rid}")
def delete_recipe(rid: int):
    db.execute("DELETE FROM recipes WHERE id = ?", (rid,))
    return {"ok": True}


class ImportIn(BaseModel):
    url: Optional[str] = None
    text: Optional[str] = None
    save: bool = True


@app.post("/api/recipes/import")
def import_recipe(body: ImportIn):
    if body.url:
        url = body.url.strip()
        existing = db.one("SELECT id FROM recipes WHERE source_url = ?", (url,))
        if existing:
            r = get_recipe(existing["id"])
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
    r = _save_recipe(data)
    r["imported_with"] = via
    return r


class GenerateIn(BaseModel):
    title: str
    description: Optional[str] = None
    plan_entry_id: Optional[int] = None


@app.post("/api/ai/generate-recipe")
def generate_recipe(body: GenerateIn):
    data = ai.generate_recipe(body.title, body.description or "", prefs())
    data["tags"] = list(dict.fromkeys((data.get("tags") or []) + ["ai"]))
    r = _save_recipe(data)
    if body.plan_entry_id:
        db.execute("UPDATE plan_entries SET recipe_id = ?, title = ? WHERE id = ?", (r["id"], r["title"], body.plan_entry_id))
    return r


# ---------------------------------------------------------------- plan

PLAN_SELECT = """
SELECT p.*, r.image_url, r.total_mins, r.servings AS recipe_servings, r.tags AS tags
FROM plan_entries p LEFT JOIN recipes r ON r.id = p.recipe_id
"""


@app.get("/api/plan")
def get_plan(start: str, end: str):
    return db.all_rows(PLAN_SELECT + " WHERE p.date BETWEEN ? AND ? ORDER BY p.date, p.meal, p.position, p.id", (start, end))


class PlanIn(BaseModel):
    date: str
    meal: str = "dinner"
    recipe_id: Optional[int] = None
    title: Optional[str] = None
    servings: Optional[int] = None
    notes: Optional[str] = None


def _next_pos(d: str, meal: str) -> int:
    r = db.one("SELECT COALESCE(MAX(position), -1) + 1 AS n FROM plan_entries WHERE date = ? AND meal = ?", (d, meal))
    return r["n"]


def _entry(eid: int) -> dict:
    e = db.one(PLAN_SELECT + " WHERE p.id = ?", (eid,))
    if not e:
        raise HTTPException(404, "Plan entry not found")
    return e


@app.post("/api/plan")
def add_plan(body: PlanIn):
    title = body.title
    if body.recipe_id:
        r = db.one("SELECT title FROM recipes WHERE id = ?", (body.recipe_id,))
        if not r:
            raise HTTPException(404, "Recipe not found")
        title = r["title"]
    if not title:
        raise HTTPException(400, "Need a recipe or a title")
    eid = db.execute(
        "INSERT INTO plan_entries(date, meal, position, recipe_id, title, servings, notes, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (body.date, body.meal, _next_pos(body.date, body.meal), body.recipe_id, title, body.servings, body.notes, db.now()),
    )
    return _entry(eid)


@app.patch("/api/plan/{eid}")
def patch_plan(eid: int, body: dict):
    _entry(eid)
    allowed = {"title", "servings", "notes", "status", "rating", "recipe_id", "date", "meal"}
    upd = {k: v for k, v in body.items() if k in allowed}
    if "recipe_id" in upd and upd["recipe_id"]:
        r = db.one("SELECT title FROM recipes WHERE id = ?", (upd["recipe_id"],))
        upd["title"] = r["title"] if r else upd.get("title")
    if upd:
        db.execute(f"UPDATE plan_entries SET {','.join(k + '=?' for k in upd)} WHERE id = ?", (*upd.values(), eid))
    e = _entry(eid)
    # a rating on a cooked meal also nudges the recipe's own rating if it has none
    if body.get("rating") and e["recipe_id"]:
        db.execute("UPDATE recipes SET rating = COALESCE(rating, ?) WHERE id = ?", (body["rating"], e["recipe_id"]))
    return e


@app.delete("/api/plan/{eid}")
def delete_plan(eid: int):
    db.execute("DELETE FROM plan_entries WHERE id = ?", (eid,))
    return {"ok": True}


class MoveIn(BaseModel):
    id: int
    date: str
    meal: str
    index: Optional[int] = None  # position within target slot; None = end


@app.post("/api/plan/move")
def move_plan(body: MoveIn):
    e = _entry(body.id)
    with db.connect() as c:
        others = [r["id"] for r in c.execute(
            "SELECT id FROM plan_entries WHERE date = ? AND meal = ? AND id != ? ORDER BY position, id",
            (body.date, body.meal, body.id)).fetchall()]
        idx = len(others) if body.index is None else max(0, min(body.index, len(others)))
        others.insert(idx, body.id)
        for pos, oid in enumerate(others):
            c.execute("UPDATE plan_entries SET date = ?, meal = ?, position = ? WHERE id = ?", (body.date, body.meal, pos, oid))
        # close the gap in the old slot
        if (e["date"], e["meal"]) != (body.date, body.meal):
            old = c.execute("SELECT id FROM plan_entries WHERE date = ? AND meal = ? ORDER BY position, id", (e["date"], e["meal"])).fetchall()
            for pos, r in enumerate(old):
                c.execute("UPDATE plan_entries SET position = ? WHERE id = ?", (pos, r["id"]))
    return _entry(body.id)


class SwapIn(BaseModel):
    a: int
    b: int


@app.post("/api/plan/swap")
def swap_plan(body: SwapIn):
    a, b = _entry(body.a), _entry(body.b)
    with db.connect() as c:
        c.execute("UPDATE plan_entries SET date = ?, meal = ?, position = ? WHERE id = ?", (b["date"], b["meal"], b["position"], a["id"]))
        c.execute("UPDATE plan_entries SET date = ?, meal = ?, position = ? WHERE id = ?", (a["date"], a["meal"], a["position"], b["id"]))
    return {"ok": True}


class SwapDaysIn(BaseModel):
    a: str
    b: str


@app.post("/api/plan/swap-days")
def swap_days(body: SwapDaysIn):
    with db.connect() as c:
        c.execute("UPDATE plan_entries SET date = '__tmp__' WHERE date = ?", (body.a,))
        c.execute("UPDATE plan_entries SET date = ? WHERE date = ?", (body.a, body.b))
        c.execute("UPDATE plan_entries SET date = ? WHERE date = '__tmp__'", (body.b,))
    return {"ok": True}


class CopyWeekIn(BaseModel):
    from_start: str
    to_start: str


@app.post("/api/plan/copy-week")
def copy_week(body: CopyWeekIn):
    f = date.fromisoformat(body.from_start)
    t = date.fromisoformat(body.to_start)
    rows = db.all_rows("SELECT * FROM plan_entries WHERE date BETWEEN ? AND ?", (f.isoformat(), (f + timedelta(days=6)).isoformat()))
    for r in rows:
        nd = (t + (date.fromisoformat(r["date"]) - f)).isoformat()
        db.execute(
            "INSERT INTO plan_entries(date, meal, position, recipe_id, title, servings, notes, created_at) VALUES(?,?,?,?,?,?,?,?)",
            (nd, r["meal"], _next_pos(nd, r["meal"]), r["recipe_id"], r["title"], r["servings"], r["notes"], db.now()),
        )
    return {"copied": len(rows)}


@app.get("/api/history")
def history(limit: int = 60):
    return db.all_rows(
        "SELECT p.date, p.meal, p.title, p.recipe_id, p.rating, p.status FROM plan_entries p "
        "WHERE p.date <= ? ORDER BY p.date DESC, p.id DESC LIMIT ?", (today(), limit))


# ---------------------------------------------------------------- AI suggestions

class SuggestIn(BaseModel):
    start: str
    days: int = 7
    meals: Optional[list[str]] = None
    prompt: str = ""
    mode: str = "mix"  # mix | library | new
    replace_ids: list[int] = []  # plan entries to suggest replacements for
    options: int = 1  # alternatives per slot


@app.post("/api/ai/suggest")
def suggest(body: SuggestIn):
    p = prefs()
    meals = body.meals or p["meals"]
    start = date.fromisoformat(body.start)
    end = start + timedelta(days=body.days - 1)
    planned = get_plan(start.isoformat(), end.isoformat())
    filled = {(e["date"], e["meal"]) for e in planned if e["id"] not in body.replace_ids}
    slots = []
    for i in range(body.days):
        d = start + timedelta(days=i)
        for m in meals:
            if (d.isoformat(), m) not in filled:
                slots.append({"date": d.isoformat(), "weekday": d.strftime("%A"), "meal": m})
    if not slots:
        return {"suggestions": [], "summary": "Every slot in that range already has a meal."}
    lib = [
        {"id": r["id"], "title": r["title"], "tags": r["tags"], "rating": r["rating"], "fav": r["favourite"] or None,
         "times": r["times_cooked"], "last": r["last_cooked"], "mins": r["total_mins"]}
        for r in list_recipes()
    ]
    hist = [{k: h[k] for k in ("date", "meal", "title", "rating", "status") if h[k]} for h in history(80)]
    around = get_plan((start - timedelta(days=3)).isoformat(), (end + timedelta(days=3)).isoformat())
    around = [{"date": e["date"], "meal": e["meal"], "title": e["title"]} for e in around if e["id"] not in body.replace_ids]
    out = ai.suggest(slots, p, lib, hist, around, body.prompt, body.mode, max(1, min(body.options, 5)))
    valid_ids = {r["id"] for r in lib}
    slot_keys = {(s["date"], s["meal"]) for s in slots}
    clean = []
    for s in out.get("suggestions", []):
        if (s.get("date"), s.get("meal")) not in slot_keys:
            continue
        if s.get("recipe_id") not in valid_ids:
            s["recipe_id"] = None
        clean.append(s)
    return {"suggestions": clean, "summary": out.get("summary", "")}


# ---------------------------------------------------------------- shopping list

def _staples() -> list[str]:
    return [ing.make_key(s) for s in prefs().get("staples", "").split(",") if s.strip()]


def _add_lines(lines: list[str], factor: float, source: str | None, skip_staples=True) -> dict:
    staples = _staples() if skip_staples else []
    added, merged, skipped = 0, 0, []
    with db.connect() as c:
        for line in lines:
            if not line or not line.strip():
                continue
            p = ing.parse(line)
            if staples and (p["key"] in staples or p["key"] in ("salt pepper", "water")):
                skipped.append(p["name"])
                continue
            qty = ing.scale(p["qty"], factor)
            unit = p["unit"]
            row = c.execute(
                "SELECT * FROM shopping_items WHERE key = ? AND checked = 0 AND COALESCE(unit,'') = ? ORDER BY id LIMIT 1",
                (p["key"], unit or "")).fetchone()
            if row and (row["qty"] is None) == (qty is None):
                srcs = json.loads(row["sources"])
                if source and source not in srcs:
                    srcs.append(source)
                newq = None if qty is None else (row["qty"] + qty)
                c.execute("UPDATE shopping_items SET qty = ?, sources = ? WHERE id = ?", (newq, json.dumps(srcs), row["id"]))
                merged += 1
            else:
                c.execute(
                    "INSERT INTO shopping_items(name, key, qty, unit, category, sources, created_at) VALUES(?,?,?,?,?,?,?)",
                    (p["name"], p["key"], qty, unit, ing.categorise(p["name"]), json.dumps([source] if source else []), db.now()))
                added += 1
    return {"added": added, "merged": merged, "skipped": skipped}


def _shop_rows():
    rows = db.all_rows("SELECT * FROM shopping_items ORDER BY checked, category, lower(name)")
    for r in rows:
        r["text"] = ing.display(r["qty"], r["unit"], r["name"])
    order = {c: i for i, c in enumerate(ing.CATEGORY_ORDER)}
    rows.sort(key=lambda r: (r["checked"], order.get(r["category"], 50), r["category"], r["name"].lower()))
    return rows


@app.get("/api/shopping")
def shopping():
    return {"items": _shop_rows(), "categories": ing.CATEGORY_ORDER}


class ItemIn(BaseModel):
    text: str


@app.post("/api/shopping/item")
def add_item(body: ItemIn):
    res = _add_lines([body.text], 1, None, skip_staples=False)
    return {**res, **shopping()}


class FromRecipeIn(BaseModel):
    recipe_id: int
    servings: Optional[int] = None
    lines: Optional[list[str]] = None  # subset chosen by the user


def _recipe_to_list(rid: int, servings: int | None, lines: list[str] | None = None) -> dict:
    r = db.one("SELECT * FROM recipes WHERE id = ?", (rid,))
    if not r:
        raise HTTPException(404, "Recipe not found")
    factor = (servings / r["servings"]) if servings and r["servings"] else 1
    return _add_lines(lines if lines is not None else r["ingredients"], factor, r["title"])


@app.post("/api/shopping/from-recipe")
def from_recipe(body: FromRecipeIn):
    res = _recipe_to_list(body.recipe_id, body.servings, body.lines)
    return {**res, **shopping()}


class FromPlanIn(BaseModel):
    start: str
    end: str
    ids: Optional[list[int]] = None


@app.post("/api/shopping/from-plan")
def from_plan(body: FromPlanIn):
    entries = [e for e in get_plan(body.start, body.end) if e["recipe_id"] and (body.ids is None or e["id"] in body.ids)]
    total = {"added": 0, "merged": 0, "skipped": [], "recipes": 0}
    for e in entries:
        res = _recipe_to_list(e["recipe_id"], e["servings"] or prefs().get("household_size"))
        total["added"] += res["added"]
        total["merged"] += res["merged"]
        total["skipped"] += res["skipped"]
        total["recipes"] += 1
    total["skipped"] = sorted(set(total["skipped"]))
    return {**total, **shopping()}


@app.patch("/api/shopping/{iid}")
def patch_item(iid: int, body: dict):
    if "text" in body:
        p = ing.parse(body["text"])
        db.execute("UPDATE shopping_items SET name=?, key=?, qty=?, unit=? WHERE id=?", (p["name"], p["key"], p["qty"], p["unit"], iid))
    if "checked" in body:
        db.execute("UPDATE shopping_items SET checked = ? WHERE id = ?", (1 if body["checked"] else 0, iid))
    if "category" in body:
        db.execute("UPDATE shopping_items SET category = ? WHERE id = ?", (body["category"], iid))
    return shopping()


@app.delete("/api/shopping/{iid}")
def delete_item(iid: int):
    db.execute("DELETE FROM shopping_items WHERE id = ?", (iid,))
    return shopping()


@app.post("/api/shopping/clear")
def clear_items(body: dict):
    if body.get("all"):
        db.execute("DELETE FROM shopping_items")
    else:
        db.execute("DELETE FROM shopping_items WHERE checked = 1")
    return shopping()


@app.post("/api/shopping/ai-tidy")
def tidy():
    rows = [r for r in _shop_rows() if not r["checked"]]
    if not rows:
        return shopping()
    out = ai.tidy_list([{"id": r["id"], "text": r["text"], "for": r["sources"]} for r in rows])
    by_id = {r["id"]: r for r in rows}
    seen = set()
    with db.connect() as c:
        for item in out.get("items", []):
            ids = [i for i in item.get("ids", []) if i in by_id and i not in seen]
            if not ids:
                continue
            seen.update(ids)
            p = ing.parse(item["text"])
            srcs = list(dict.fromkeys(s for i in ids for s in by_id[i]["sources"]))
            c.execute("UPDATE shopping_items SET name=?, key=?, qty=?, unit=?, category=?, sources=? WHERE id=?",
                      (p["name"], p["key"], p["qty"], p["unit"], item.get("category", "Other"), json.dumps(srcs), ids[0]))
            for extra in ids[1:]:
                c.execute("DELETE FROM shopping_items WHERE id = ?", (extra,))
    return shopping()


# ---------------------------------------------------------------- backup

@app.get("/api/export")
def export():
    return JSONResponse(
        {
            "version": VERSION,
            "exported": db.now(),
            "preferences": prefs(),
            "recipes": db.all_rows("SELECT * FROM recipes"),
            "plan": db.all_rows("SELECT * FROM plan_entries"),
            "shopping": db.all_rows("SELECT * FROM shopping_items"),
        },
        headers={"Content-Disposition": f'attachment; filename="mealplanner-backup-{today()}.json"'},
    )


# ---------------------------------------------------------------- frontend

app.mount("/static", StaticFiles(directory=STATIC), name="static")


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
    return FileResponse(os.path.join(STATIC, "index.html"))
