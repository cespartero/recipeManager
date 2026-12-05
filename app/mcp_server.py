"""MCP server (Model Context Protocol) so AI tools can use the meal planner.

Transport: Streamable HTTP at POST /mcp, answering each JSON-RPC request with a JSON response (no streaming,
no server-initiated messages, stateless). Speaks the initialize handshake (protocol 2024-11-05 to 2025-11-25);
newer clients that probe `server/discover` get "method not found" and fall back to the handshake.

Sign-in: `Authorization: Bearer mpat_...`, a personal access token the user creates in the app.
Every tool acts as that user, so it sees and changes only their family's plan, list and preferences.
"""
import json
from datetime import date, timedelta

from fastapi import HTTPException

SERVER_INFO = {"name": "meal-planner", "title": "Meal Planner"}
VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]  # newest first
INSTRUCTIONS = (
    "Meal Planner for one family: a shared recipe library, the family's meal plan (dated breakfast/lunch/dinner "
    "slots), their shopping list and preferences. Dates are YYYY-MM-DD in the family's local time; call get_today "
    "if you need the date. Typical flows: look at get_meal_plan, then add_meal / move_meal / swap_meals; "
    "search_recipes before adding a recipe to the plan; add_plan_to_shopping_list to build the list for a week."
)


def _m():
    from . import main  # late import: main imports this module
    return main


def _today() -> date:
    return date.fromisoformat(_m().today())


def _week(start: str | None, days: int | None):
    s = date.fromisoformat(start) if start else _today()
    return s.isoformat(), (s + timedelta(days=(days or 7) - 1)).isoformat()


def _slim_recipe(r: dict) -> dict:
    keep = ("id", "title", "tags", "total_mins", "servings", "rating", "favourite", "times_cooked", "last_cooked",
            "next_planned", "source_url", "added_by_family", "can_edit", "shared")
    return {k: r.get(k) for k in keep if r.get(k) not in (None, [], "")}


def _slim_entry(e: dict) -> dict:
    keep = ("id", "date", "meal", "title", "recipe_id", "servings", "notes", "status", "rating", "total_mins", "listed_at")
    return {k: e.get(k) for k in keep if e.get(k) not in (None, "")}


def _slim_list(data: dict, include_checked=True) -> dict:
    items = [{"id": i["id"], "text": i["text"], "section": i["category"], "checked": i["checked"],
              **({"for": i["sources"]} if i["sources"] else {})}
             for i in data["items"] if include_checked or not i["checked"]]
    return {"items": items, "unchecked": sum(1 for i in data["items"] if not i["checked"])}


# ---------------------------------------------------------------- tools
# Each: name -> (description, input schema, handler(args) -> result, read_only)

DATE = {"type": "string", "description": "Date as YYYY-MM-DD"}
MEAL = {"type": "string", "enum": ["breakfast", "lunch", "dinner"], "description": "Defaults to dinner"}


def t_today(a):
    t = _today()
    p = _m().prefs()
    return {"today": t.isoformat(), "weekday": t.strftime("%A"), "family": _m().me()["family_name"],
            "meals_planned": p["meals"], "week_starts_on": p["week_start"]}


def t_get_plan(a):
    start, end = _week(a.get("start"), a.get("days"))
    return {"start": start, "end": end, "meals": [_slim_entry(e) for e in _m().get_plan(start, end)],
            "day_notes": _m().get_day_notes(start, end)}


def t_set_day_note(a):
    m = _m()
    return m.put_day_note(a["date"], m.DayNoteIn(note=a.get("note") or ""))


def t_add_meal(a):
    m = _m()
    if not a.get("recipe_id") and not a.get("title"):
        raise HTTPException(400, "Give recipe_id (from search_recipes) or a title such as 'Leftovers'.")
    e = m.add_plan(m.PlanIn(date=a["date"], meal=a.get("meal") or "dinner", recipe_id=a.get("recipe_id"),
                            title=a.get("title"), servings=a.get("servings"), notes=a.get("notes")))
    return _slim_entry(e)


def t_update_meal(a):
    m = _m()
    fields = {k: a[k] for k in ("title", "recipe_id", "servings", "notes", "status", "rating") if k in a}
    return _slim_entry(m.patch_plan(a["entry_id"], fields))


def t_move_meal(a):
    m = _m()
    e = m._entry(a["entry_id"])
    return _slim_entry(m.move_plan(m.MoveIn(id=a["entry_id"], date=a["date"], meal=a.get("meal") or e["meal"])))


def t_swap_meals(a):
    m = _m()
    m.swap_plan(m.SwapIn(a=a["entry_id_a"], b=a["entry_id_b"]))
    return {"swapped": True}


def t_remove_meal(a):
    _m()._entry(a["entry_id"])
    _m().delete_plan(a["entry_id"])
    return {"removed": a["entry_id"]}


def t_search_recipes(a):
    rows = _m().list_recipes(q=a.get("query") or "", tag=a.get("tag") or "")
    if a.get("favourites_only"):
        rows = [r for r in rows if r["favourite"]]
    limit = max(1, min(int(a.get("limit") or 25), 100))
    return {"count": len(rows), "recipes": [_slim_recipe(r) for r in rows[:limit]]}


def t_get_recipe(a):
    r = _m().get_recipe(a["recipe_id"])
    out = _slim_recipe(r)
    out.update({k: r.get(k) for k in ("description", "ingredients", "instructions", "notes", "prep_mins", "cook_mins") if r.get(k)})
    return out


def t_create_recipe(a):
    m = _m()
    ingredients = [x.strip() for x in a.get("ingredients") or [] if x and x.strip()]
    steps = [x.strip() for x in a.get("instructions") or [] if x and x.strip()]
    if not (a.get("title") or "").strip():
        raise HTTPException(400, "Give the recipe a title.")
    if not ingredients:
        raise HTTPException(400, "Give at least one ingredient, one per item, quantity first (e.g. '500g beef mince').")
    if a.get("plan_entry_id"):
        m._entry(a["plan_entry_id"])  # check before saving anything
    similar = [{"id": r["id"], "title": r["title"]} for r in m.list_recipes() if m._same_dish(r["title"], a["title"])]
    body = m.RecipeIn(
        title=a["title"].strip(), ingredients=ingredients, instructions=steps,
        servings=a.get("servings"), prep_mins=a.get("prep_mins"), cook_mins=a.get("cook_mins"),
        tags=a.get("tags") or [], description=a.get("description"), notes=a.get("notes"),
        source_url=a.get("source_url"), image_url=a.get("image_url"), shared=bool(a.get("shared")),
    )
    r = m.create_recipe(body)
    if a.get("plan_entry_id"):
        m._attach_to_plan(r, a["plan_entry_id"])
    out = {**_slim_recipe(r), "ingredients": r["ingredients"], "instructions": r["instructions"]}
    if similar:
        out["similar_in_library"] = similar
        out["note"] = "The library already had a recipe with a similar name; tell the user in case it's a duplicate."
    if a.get("plan_entry_id"):
        out["planned_for_entry"] = a["plan_entry_id"]
    return out


def t_update_recipe(a):
    m = _m()
    rid = a["recipe_id"]
    before = m.get_recipe(rid)
    fields = {k: v for k, v in a.items() if k != "recipe_id"}
    if "ingredients" in fields:
        fields["ingredients"] = [x.strip() for x in fields["ingredients"] if x and x.strip()]
        if not fields["ingredients"]:
            raise HTTPException(400, "A recipe needs at least one ingredient.")
    if "instructions" in fields:
        fields["instructions"] = [x.strip() for x in fields["instructions"] if x and x.strip()]
    if "title" in fields and not fields["title"].strip():
        raise HTTPException(400, "The title can't be empty.")
    if not fields:
        raise HTTPException(400, "Nothing to change: give at least one field.")
    shared = [k for k in fields if k in m.SHARED_FIELDS or k == "shared"]
    if shared and not before["can_edit"]:
        raise HTTPException(403, f"'{before['title']}' was added by {before.get('added_by_family') or 'another family'}, so its "
                                 f"{', '.join(shared)} can't be changed. You can still set this family's rating, favourite and notes, "
                                 "or create_recipe your own version.")
    r = m.patch_recipe(rid, fields)
    out = {**_slim_recipe(r), "changed": sorted(fields)}
    for k in ("ingredients", "instructions", "notes", "description"):
        if k in fields:
            out[k] = r.get(k)
    return out


def t_delete_recipe(a):
    m = _m()
    r = m.get_recipe(a["recipe_id"])
    if not r["can_edit"]:
        raise HTTPException(403, f"'{r['title']}' was added by {r.get('added_by_family') or 'another family'}; only they or the app admin can delete it.")
    planned = m.db.all_rows("SELECT date FROM plan_entries WHERE recipe_id = ? AND family_id = ? AND date >= ?",
                            (r["id"], m.family_id(), m.today()))
    m.delete_recipe(r["id"])
    out = {"deleted": r["title"], "recipe_id": r["id"]}
    if planned:
        out["note"] = (f"{len(planned)} upcoming planned meal(s) used it ({', '.join(p['date'] for p in planned)}); "
                       "they keep the name but no longer link to a recipe.")
    return out


def t_import_recipe(a):
    m = _m()
    r = m.import_recipe(m.ImportIn(url=a["url"], plan_entry_id=a.get("plan_entry_id")))
    return {**_slim_recipe(r), "already_in_library": bool(r.get("duplicate"))}


def t_find_online(a):
    m = _m()
    res = m.find_recipes(m.FindIn(query=a["query"], description=a.get("description"), count=a.get("count") or 4))
    keep = ("url", "title", "site", "why", "total_mins", "servings", "ingredient_count", "ingredients", "library_id")
    return {"results": [{k: h.get(k) for k in keep if h.get(k) not in (None, [])} for h in res["results"]],
            "next": "Use import_recipe with a url to add one to the library (pass plan_entry_id to also use it for a planned meal)."}


def t_suggest(a):
    m = _m()
    res = m.suggest(m.SuggestIn(start=a.get("start") or _today().isoformat(), days=a.get("days") or 7,
                                prompt=a.get("request") or "", mode=a.get("mode") or "mix"))
    res["next"] = "Nothing has been planned yet. Use add_meal for the ones the user wants (recipe_id, or title for new ideas)."
    return res


def t_get_list(a):
    return _slim_list(_m().shopping(), include_checked=bool(a.get("include_checked")))


def t_add_items(a):
    m = _m()
    for text in a["items"]:
        m.add_item(m.ItemIn(text=text))
    return _slim_list(m.shopping(), include_checked=False)


def t_recipe_to_list(a):
    m = _m()
    res = m.from_recipe(m.FromRecipeIn(recipe_id=a["recipe_id"], servings=a.get("servings")))
    return {"added": res["added"], "merged": res["merged"], "skipped_staples": res["skipped"], **_slim_list(res, False)}


def t_plan_to_list(a):
    m = _m()
    start, end = _week(a.get("start"), a.get("days"))
    res = m.from_plan(m.FromPlanIn(start=start, end=end, ids=a.get("entry_ids")))
    return {"recipes": res["recipes"], "added": res["added"], "merged": res["merged"], "skipped_staples": res["skipped"],
            **_slim_list(res, False)}


def t_check_item(a):
    return _slim_list(_m().patch_item(a["item_id"], {"checked": a.get("checked", True)}), False)


def t_remove_item(a):
    return _slim_list(_m().delete_item(a["item_id"]), False)


def t_clear_checked(a):
    return _slim_list(_m().clear_items({"all": False}), False)


def t_get_prefs(a):
    return _m().prefs()


def t_update_prefs(a):
    return _m().put_prefs({k: v for k, v in a.items() if k in _m().DEFAULT_PREFS})


def t_history(a):
    return {"meals": _m().history(max(1, min(int(a.get("limit") or 30), 200)))}


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or [], "additionalProperties": False}


TOOLS = {
    "get_today": ("Today's date, the family name, and which meals the family plans. Call first if unsure of the date.",
                  _obj({}), t_today, True),
    "get_meal_plan": ("The family's planned meals and day notes for a date range (default: 7 days from today). Each meal has an id used by other tools.",
                      _obj({"start": DATE, "days": {"type": "integer", "minimum": 1, "maximum": 62, "description": "Number of days, default 7"}}),
                      t_get_plan, True),
    "set_day_note": ("Set or clear the note shown on a day of the plan, e.g. 'Office day' or 'Appointment at 5'. Suggestions take it into account. Empty note clears it.",
                     _obj({"date": DATE, "note": {"type": "string", "maxLength": 200}}, ["date"]), t_set_day_note, False),
    "add_meal": ("Plan a meal on a date: a library recipe (recipe_id from search_recipes) or free text (title, e.g. 'Leftovers', 'Tacos').",
                 _obj({"date": DATE, "meal": MEAL, "recipe_id": {"type": "integer"}, "title": {"type": "string"},
                       "servings": {"type": "integer", "minimum": 1}, "notes": {"type": "string"}}, ["date"]),
                 t_add_meal, False),
    "update_meal": ("Change a planned meal: switch recipe or title, servings, notes, mark it cooked/skipped, or rate it 1–5 after eating.",
                    _obj({"entry_id": {"type": "integer"}, "recipe_id": {"type": "integer"}, "title": {"type": "string"},
                          "servings": {"type": "integer", "minimum": 1}, "notes": {"type": "string"},
                          "status": {"type": "string", "enum": ["planned", "cooked", "skipped"]},
                          "rating": {"type": "integer", "minimum": 1, "maximum": 5}}, ["entry_id"]),
                    t_update_meal, False),
    "move_meal": ("Move a planned meal to another date (and optionally another meal slot).",
                  _obj({"entry_id": {"type": "integer"}, "date": DATE, "meal": MEAL}, ["entry_id", "date"]), t_move_meal, False),
    "swap_meals": ("Swap two planned meals' days and slots.",
                   _obj({"entry_id_a": {"type": "integer"}, "entry_id_b": {"type": "integer"}}, ["entry_id_a", "entry_id_b"]), t_swap_meals, False),
    "remove_meal": ("Remove a meal from the plan (the recipe stays in the library).",
                    _obj({"entry_id": {"type": "integer"}}, ["entry_id"]), t_remove_meal, False),
    "search_recipes": ("Search the shared recipe library by name, tag or ingredient. Includes this family's rating, favourite flag and when they last had it. Empty query lists everything.",
                       _obj({"query": {"type": "string"}, "tag": {"type": "string"}, "favourites_only": {"type": "boolean"},
                             "limit": {"type": "integer", "minimum": 1, "maximum": 100}}), t_search_recipes, True),
    "get_recipe": ("A library recipe in full: ingredients, method, times, the family's notes and rating.",
                   _obj({"recipe_id": {"type": "integer"}}, ["recipe_id"]), t_get_recipe, True),
    "create_recipe": ("Write a new recipe into the recipe library, owned by the user's family. It's private to the family unless shared is true "
                      "(ask the user if unsure). Use for the family's own recipes or one the user "
                      "dictates. Ingredients one per item with quantity and metric unit first (e.g. '500g beef mince', '2 tbsp soy sauce') so they "
                      "scale and merge on the shopping list; instructions one step per item. Pass plan_entry_id to use it for a planned meal.",
                      _obj({"title": {"type": "string"},
                            "ingredients": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                            "instructions": {"type": "array", "items": {"type": "string"}, "description": "One step per item"},
                            "servings": {"type": "integer", "minimum": 1}, "prep_mins": {"type": "integer", "minimum": 0},
                            "cook_mins": {"type": "integer", "minimum": 0},
                            "tags": {"type": "array", "items": {"type": "string"}, "description": "Short lowercase tags, e.g. 'italian', 'quick', 'vegetarian'"},
                            "description": {"type": "string", "description": "One or two sentences"},
                            "notes": {"type": "string", "description": "The family's private notes on it"},
                            "shared": {"type": "boolean", "description": "true: every family can see and use it. Default false: only this family."},
                            "source_url": {"type": "string"}, "image_url": {"type": "string"},
                            "plan_entry_id": {"type": "integer", "description": "Also use it for this planned meal"}},
                           ["title", "ingredients"]), t_create_recipe, False),
    "update_recipe": ("Change a library recipe. Only the fields given change; ingredients and instructions replace the whole list (send the full new list). "
                      "The recipe itself can be changed only if the user's family added it (can_edit in search_recipes/get_recipe). "
                      "Any recipe can get this family's own rating, favourite and private notes.",
                      _obj({"recipe_id": {"type": "integer"}, "title": {"type": "string"},
                            "ingredients": {"type": "array", "items": {"type": "string"}, "minItems": 1},
                            "instructions": {"type": "array", "items": {"type": "string"}},
                            "servings": {"type": "integer", "minimum": 1}, "prep_mins": {"type": "integer", "minimum": 0},
                            "cook_mins": {"type": "integer", "minimum": 0}, "tags": {"type": "array", "items": {"type": "string"}},
                            "description": {"type": "string"}, "source_url": {"type": "string"}, "image_url": {"type": "string"},
                            "notes": {"type": "string", "description": "This family's private notes"},
                            "shared": {"type": "boolean", "description": "Share with every family (true) or keep to this family (false). Only the family that added it can change this."},
                            "rating": {"type": "integer", "minimum": 1, "maximum": 5, "description": "This family's rating"},
                            "favourite": {"type": "boolean", "description": "This family's favourite flag"}},
                           ["recipe_id"]), t_update_recipe, False),
    "delete_recipe": ("Delete a recipe from the shared library, for every family. Only recipes the user's family added (or any, for the app admin). "
                      "Planned meals that used it keep their name. Confirm with the user first.",
                      _obj({"recipe_id": {"type": "integer"}}, ["recipe_id"]), t_delete_recipe, False),
    "import_recipe": ("Add a recipe to the library from a web page or a video link (YouTube, TikTok, Instagram…). Optionally attach it to a planned meal.",
                      _obj({"url": {"type": "string"}, "plan_entry_id": {"type": "integer", "description": "Also use it for this planned meal"}}, ["url"]),
                      t_import_recipe, False),
    "find_recipes_online": ("Search recipe websites for real recipes matching an idea and preview them (nothing is saved). Uses web search; takes ~20s.",
                            _obj({"query": {"type": "string"}, "description": {"type": "string"},
                                  "count": {"type": "integer", "minimum": 2, "maximum": 6}}, ["query"]), t_find_online, True),
    "suggest_meals": ("Ideas for the empty slots in a date range, based on the family's preferences, ratings and recent meals. Nothing is planned until you call add_meal.",
                      _obj({"start": DATE, "days": {"type": "integer", "minimum": 1, "maximum": 14},
                            "request": {"type": "string", "description": "Extra wishes, e.g. 'cheap week', 'use up pumpkin'"},
                            "mode": {"type": "string", "enum": ["mix", "library", "new"]}}), t_suggest, True),
    "get_shopping_list": ("The family's shopping list grouped by supermarket section.",
                          _obj({"include_checked": {"type": "boolean", "description": "Include items already ticked off"}}), t_get_list, True),
    "add_to_shopping_list": ("Add items to the shopping list, e.g. ['2L milk', '6 eggs']. Matching items are combined.",
                             _obj({"items": {"type": "array", "items": {"type": "string"}, "minItems": 1}}, ["items"]), t_add_items, False),
    "add_recipe_to_shopping_list": ("Add a library recipe's ingredients to the list, scaled to servings; pantry staples are skipped.",
                                    _obj({"recipe_id": {"type": "integer"}, "servings": {"type": "integer", "minimum": 1}}, ["recipe_id"]),
                                    t_recipe_to_list, False),
    "add_plan_to_shopping_list": ("Add the ingredients for planned recipes in a date range (default: next 7 days) to the list. "
                                  "Pass entry_ids to add only some meals (get_meal_plan shows listed_at for meals already added).",
                                  _obj({"start": DATE, "days": {"type": "integer", "minimum": 1, "maximum": 31},
                                        "entry_ids": {"type": "array", "items": {"type": "integer"}}}), t_plan_to_list, False),
    "check_shopping_item": ("Tick an item off the shopping list (or untick it with checked=false).",
                            _obj({"item_id": {"type": "integer"}, "checked": {"type": "boolean"}}, ["item_id"]), t_check_item, False),
    "remove_shopping_item": ("Delete an item from the shopping list.", _obj({"item_id": {"type": "integer"}}, ["item_id"]), t_remove_item, False),
    "clear_checked_items": ("Remove all ticked-off items from the shopping list.", _obj({}), t_clear_checked, False),
    "get_preferences": ("The family's preferences: household size, meals planned, likes, dislikes, dietary needs, busy nights, pantry staples, metric or imperial units.",
                        _obj({}), t_get_prefs, True),
    "update_preferences": ("Change family preferences. Only the fields given are changed.",
                           _obj({"household_size": {"type": "integer", "minimum": 1}, "meals": {"type": "array", "items": MEAL},
                                 "dietary": {"type": "string"}, "likes": {"type": "string"}, "dislikes": {"type": "string"},
                                 "cuisines": {"type": "string"}, "busy_nights": {"type": "array", "items": {"type": "string"}},
                                 "max_weeknight_mins": {"type": "integer"}, "staples": {"type": "string"}, "notes": {"type": "string"},
                                 "units": {"type": "string", "enum": ["metric", "imperial"], "description": "How amounts are shown in the app. Recipes are stored as written."}}),
                           t_update_prefs, False),
    "get_meal_history": ("Recent meals the family had (newest first), with ratings and whether they were cooked or skipped.",
                         _obj({"limit": {"type": "integer", "minimum": 1, "maximum": 200}}), t_history, True),
}


def _tool_list() -> list[dict]:
    out = []
    for name, (desc, schema, _, ro) in TOOLS.items():
        out.append({"name": name, "description": desc, "inputSchema": schema,
                    "annotations": {"readOnlyHint": ro, "destructiveHint": name in ("remove_meal", "remove_shopping_item", "clear_checked_items", "delete_recipe"),
                                    "openWorldHint": name in ("import_recipe", "find_recipes_online")}})
    return out


# ---------------------------------------------------------------- JSON-RPC

def _err(id_, code, message, data=None):
    e = {"code": code, "message": message}
    if data is not None:
        e["data"] = data
    return {"jsonrpc": "2.0", "id": id_, "error": e}


def _call_tool(params: dict) -> dict:
    name = params.get("name")
    args = params.get("arguments") or {}
    if name not in TOOLS:
        raise KeyError(name)
    handler = TOOLS[name][2]
    try:
        result = handler(args)
    except HTTPException as e:
        return {"content": [{"type": "text", "text": str(e.detail)}], "isError": True}
    except KeyError as e:
        return {"content": [{"type": "text", "text": f"Missing argument: {e.args[0]}"}], "isError": True}
    except Exception as e:  # tool errors go back to the model, not as protocol errors
        msg = str(getattr(e, "detail", None) or e) or e.__class__.__name__
        return {"content": [{"type": "text", "text": msg}], "isError": True}
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, default=str)}],
            "structuredContent": result if isinstance(result, dict) else {"result": result}, "isError": False}


def handle_message(msg: dict) -> dict | None:
    """One JSON-RPC message. Returns the response, or None for notifications."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        if isinstance(msg, dict) and ("result" in msg or "error" in msg):
            return None  # a response from the client: nothing to do
        return _err(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid request")
    method, id_, params = msg["method"], msg.get("id"), msg.get("params") or {}
    if "id" not in msg:
        return None  # notification (e.g. notifications/initialized)
    if method == "initialize":
        asked = params.get("protocolVersion")
        return {"jsonrpc": "2.0", "id": id_, "result": {
            "protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {**SERVER_INFO, "version": _m().VERSION},
            "instructions": INSTRUCTIONS,
        }}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": id_, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": id_, "result": {"tools": _tool_list()}}
    if method == "tools/call":
        try:
            return {"jsonrpc": "2.0", "id": id_, "result": _call_tool(params)}
        except KeyError:
            return _err(id_, -32602, f"Unknown tool: {params.get('name')}")
    if method in ("resources/list", "resources/templates/list"):
        return {"jsonrpc": "2.0", "id": id_, "result": {"resources" if method == "resources/list" else "resourceTemplates": []}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": id_, "result": {"prompts": []}}
    return _err(id_, -32601, f"Method not found: {method}")
