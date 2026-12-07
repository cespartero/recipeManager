"""Claude API calls. Every call forces a tool so we always get structured JSON back."""
import json
import logging
import os
import time

import anthropic

MODEL = (os.environ.get("ANTHROPIC_MODEL") or "").strip() or "claude-sonnet-5-5"
# Prompt caching: on for calls that send the same opening text again within minutes (suggestions and their
# follow-ups, web recipe search). One-off calls skip it, as a cache write costs more than a normal input.
PROMPT_CACHE = os.environ.get("PROMPT_CACHE", "on").strip().lower() not in ("0", "off", "false", "no")
log = logging.getLogger("mealplanner.ai")
CACHE = {"type": "ephemeral"}


_NO_THINKING_OK = True  # cleared if the model won't accept turning thinking off


def _create(label: str, cache: bool, quick: bool = False, **kw):
    """One API call. With cache=True the request gets automatic prompt caching (a top-level cache_control).
    quick=True turns extended thinking off: for small, mechanical jobs (tidying a list) thinking only adds wait."""
    global _NO_THINKING_OK
    if cache and PROMPT_CACHE:
        kw["cache_control"] = CACHE
    started = time.monotonic()
    if quick and _NO_THINKING_OK:
        try:
            resp = client().messages.create(model=MODEL, thinking={"type": "disabled"}, **kw)
        except anthropic.BadRequestError as e:
            if "thinking" not in str(e).lower():
                raise
            _NO_THINKING_OK = False  # this model wants its default; don't ask again
            resp = client().messages.create(model=MODEL, **kw)
    else:
        resp = client().messages.create(model=MODEL, **kw)
    u = resp.usage
    log.info("%s: %s %.1fs input=%s cache_write=%s cache_read=%s output=%s", label, MODEL, time.monotonic() - started,
             u.input_tokens, u.cache_creation_input_tokens or 0, u.cache_read_input_tokens or 0, u.output_tokens)
    return resp
_client = None


class AIError(Exception):
    pass


def _key() -> str:
    return (os.environ.get("ANTHROPIC_API_KEY") or "").strip()


def configured() -> bool:
    return bool(_key())


def client() -> anthropic.Anthropic:
    global _client
    if not configured():
        raise AIError("AI is not set up: add ANTHROPIC_API_KEY to the container's environment.")
    if _client is None:
        _client = anthropic.Anthropic(api_key=_key(), timeout=120, max_retries=2)
    return _client


def _structured(system: str, content, tool_name: str, description: str, schema: dict, max_tokens: int, cache: bool = False,
                quick: bool = False) -> dict:
    """Ask Claude to answer by calling one tool, and return the tool's input.

    Newer models don't accept a forced tool_choice, so the tool is offered with tool_choice "auto" and the
    instructions say to use it. If Claude answers in plain text instead, it's asked once more, then any JSON
    in its reply is used as a last resort."""
    tool = {"name": tool_name, "description": description, "input_schema": schema}
    system = f"{system}\n\nAlways answer by calling the {tool_name} tool exactly once. Don't reply in plain text."
    messages = [{"role": "user", "content": content}]
    for attempt in range(2):
        try:
            resp = _create(tool_name, cache, quick, max_tokens=max_tokens, system=system, tools=[tool],
                           tool_choice={"type": "auto"}, messages=messages)
        except anthropic.APIStatusError as e:
            raise AIError(f"Claude API error {e.status_code}: {getattr(e, 'message', str(e))}") from e
        except anthropic.APIError as e:
            raise AIError(f"Claude API error: {e}") from e
        for block in resp.content:
            if block.type == "tool_use" and block.name == tool_name:
                return block.input
        text = "".join(getattr(b, "text", "") for b in resp.content)
        if attempt == 0:
            messages = messages + [
                {"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in resp.content if b.type in ("text", "thinking", "redacted_thinking")] or "(no answer)"},
                {"role": "user", "content": f"Please give that answer by calling the {tool_name} tool."},
            ]
            continue
        found = _json_in(text)
        if found is not None:
            return found
    raise AIError("Claude didn't return a structured answer. Try again.")


def _json_in(text: str):
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def call_tool(system: str, prompt, tool_name: str, description: str, schema: dict, max_tokens=8000, cache: bool = False,
              quick: bool = False) -> dict:
    return _structured(system, prompt, tool_name, description, schema, max_tokens, cache, quick)


RECIPE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string", "description": "One or two sentences."},
        "servings": {"type": "integer"},
        "prep_mins": {"type": "integer"},
        "cook_mins": {"type": "integer"},
        "ingredients": {
            "type": "array", "items": {"type": "string"},
            "description": "One ingredient per line with quantity and metric unit first, e.g. '500g beef mince', '2 tbsp soy sauce'.",
        },
        "instructions": {"type": "array", "items": {"type": "string"}, "description": "One step per item."},
        "tags": {"type": "array", "items": {"type": "string"}, "description": "Short lowercase tags: cuisine, protein, 'quick', 'vegetarian', etc."},
    },
    "required": ["title", "ingredients", "instructions"],
}

RECIPE_SYSTEM = (
    "You help an Australian family with home cooking. Use metric units and Australian ingredient names "
    "(capsicum, coriander, spring onion, beef mince, plain flour)."
)


PASTED_RULES = (
    " This is the family's own recipe, typed or pasted by them. Keep every amount and unit exactly as written "
    "(\"1 cup\" stays \"1 cup\"; do not convert to grams or millilitres), keep their wording, and list only the "
    "ingredients they listed: don't add ones that a step mentions but the list leaves out. Only split it into title, "
    "ingredients and steps, and tidy obvious typos."
)


def extract_recipe(page_text: str, url: str | None = None) -> dict:
    src = f"Source URL: {url}\n\n" if url else ""
    rules = RECIPE_SYSTEM + " Extract the recipe exactly as written; do not invent ingredients or steps."
    if not url:  # pasted by the family: keep it theirs
        rules = "You help an Australian family with home cooking." + PASTED_RULES
    return call_tool(
        rules + " If there is no recipe in the text, return title 'NO_RECIPE' with empty lists.",
        f"{src}Extract the recipe from this content:\n\n<content>\n{page_text[:30000]}\n</content>",
        "save_recipe", "Save the extracted recipe.", RECIPE_SCHEMA,
    )


def extract_recipe_from_video(title: str, description: str, transcript: str, frames: list[str], url: str | None) -> dict:
    content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": f}} for f in frames]
    content.append({"type": "text", "text": (
        f"This is a cooking video{(' (' + url + ')') if url else ''}. "
        f"{'The images are frames taken evenly through it. ' if frames else ''}"
        "Write up the recipe it shows.\n\n"
        f"<title>{title}</title>\n<caption>{description[:8000]}</caption>\n<transcript>{transcript[:30000]}</transcript>\n\n"
        "Combine everything: the caption often lists ingredients, the speech gives the method, and the frames show "
        "on-screen text and quantities. Translate to English if needed. Only give a quantity when the video states "
        "or shows it; otherwise list the ingredient without one. Write the method as clear numbered steps. "
        "If there is no recipe, return title 'NO_RECIPE' with empty lists."
    )})
    return _structured(RECIPE_SYSTEM, content, "save_recipe", "Save the recipe.", RECIPE_SCHEMA, 8000)


def generate_recipe(title: str, description: str, prefs: dict) -> dict:
    return call_tool(
        RECIPE_SYSTEM + " Write practical weeknight-friendly recipes using supermarket ingredients (Coles/Woolworths).",
        f"Household preferences:\n{json.dumps(prefs, indent=1)}\n\n"
        f"Write a full recipe for: {title}\n{description or ''}\n"
        f"Default servings: {prefs.get('household_size') or 4}.",
        "save_recipe", "Save the recipe.", RECIPE_SCHEMA,
    )


SUGGEST_SCHEMA = {
    "type": "object",
    "properties": {
        "suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "date": {"type": "string", "description": "YYYY-MM-DD, one of the requested slots"},
                    "meal": {"type": "string"},
                    "recipe_id": {"type": ["integer", "null"], "description": "ID from the library, or null for a new idea"},
                    "title": {"type": "string"},
                    "description": {"type": "string", "description": "For new ideas: a one-line description of the dish."},
                    "reason": {"type": "string", "description": "Short reason, under 15 words."},
                },
                "required": ["date", "meal", "title", "reason"],
            },
        },
        "summary": {"type": "string", "description": "One or two sentences on the overall plan."},
    },
    "required": ["suggestions"],
}


def suggest(slots: list[dict], prefs: dict, library: list[dict], history: list[dict], planned: list[dict], extra: str,
            mode: str, options: int = 1, avoid: list[str] | None = None) -> dict:
    """Ideas for the given slots. The caller enforces the mode and removes repeats; this asks clearly."""
    avoid = avoid or []
    if mode == "library":
        source = (f"Recipe library (id, title, tags, rating out of 5, times cooked, last cooked, minutes):\n{json.dumps(library)}\n\n"
                  "ONLY suggest recipes from this library. Every suggestion must have its recipe_id.")
    elif mode == "new":
        titles = [r["title"] for r in library]
        source = ("ONLY suggest NEW dishes: every suggestion has recipe_id null, and must not be any of these recipes the "
                  f"family already has, or close variations of them:\n{json.dumps(titles)}\n"
                  "Give each a specific, appealing name and a one-line description. Range widely across cuisines and proteins.")
    else:
        source = (f"Recipe library (id, title, tags, rating out of 5, times cooked, last cooked, minutes):\n{json.dumps(library)}\n\n"
                  "Mix it up: mostly library recipes the family rates well and hasn't had recently (with recipe_id), "
                  "plus one or two new dishes to try (recipe_id null).")
    per_slot = "one suggestion per slot" if options == 1 else f"{options} clearly different options per slot"
    # The family's profile, library and history come first and stay the same across "Replace unticked" and
    # the follow-up calls that fill gaps, so they're cached; the slots and the avoid list change, so they come after.
    stable = f"""Household preferences:
{json.dumps(prefs, indent=1)}

{source}

Recent meals, newest first:
{json.dumps(history)}"""
    request = f"""Suggest meals for these slots:
{json.dumps(slots)}

Already planned around these dates:
{json.dumps(planned)}
{f"""
Do NOT suggest any of these dishes (already suggested or recently eaten), nor close variations of them:
{json.dumps(avoid)}
""" if avoid else ""}
Rules:
- {per_slot}; every dish in your answer must be different from every other dish in it.
- No dish eaten in the last 2 weeks, and not the same main protein on consecutive days.
- Respect dislikes and dietary needs strictly. Keep busy nights within the quick-cooking limit.
- A slot's day_note says what's happening that day (e.g. "appointment at 5", "office day"): fit the meal to it.
{('- The user also asked: ' + extra) if extra else ''}"""
    stable_block = {"type": "text", "text": stable}
    if PROMPT_CACHE:
        stable_block["cache_control"] = CACHE  # explicit breakpoint at the end of the part that repeats
    return call_tool(
        "You are a family meal planner for an Australian household. Be practical, varied and specific.",
        [stable_block, {"type": "text", "text": request}],
        "propose_meals", "Propose meals for the slots.", SUGGEST_SCHEMA, max_tokens=6000, cache=True,
    )


AISLES = ["Fruit & Veg", "Meat & Seafood", "Dairy & Eggs", "Bakery", "Pantry", "Herbs & Spices", "Frozen", "Drinks", "Household", "Other"]

TIDY_SCHEMA = {
    "type": "object",
    "properties": {
        "changes": {
            "type": "array",
            "description": "Only lines that change. Leave out every item that is already fine.",
            "items": {
                "type": "object",
                "properties": {
                    "ids": {"type": "array", "items": {"type": "integer"},
                            "description": "The item ids this line replaces: two or more to merge, or one to reword"},
                    "text": {"type": "string", "description": "What to buy, amount first, e.g. '1 bunch parsley', '1.1kg chicken thighs'"},
                    "category": {"type": "string", "enum": AISLES},
                },
                "required": ["ids", "text", "category"],
            },
        },
        "moves": {
            "type": "array",
            "description": "Items that are fine but in the wrong section",
            "items": {"type": "object", "properties": {"id": {"type": "integer"}, "category": {"type": "string", "enum": AISLES}},
                      "required": ["id", "category"]},
        },
    },
    "required": ["changes"],
}


def tidy_list(items: list[dict]) -> dict:
    """Only the changes, so a long list comes back quickly: merges, rewordings and aisle moves."""
    return call_tool(
        "You tidy supermarket shopping lists for an Australian household shopping at Woolworths or Coles.",
        "Look for:\n"
        "1. The same thing to buy listed more than once, even if worded differently: 'chicken thighs' and 'chicken thigh fillets'; "
        "'extra chopped fresh parsley' and '1/2 cup finely chopped fresh parsley' (one bunch of parsley covers both); "
        "'1 tbsp butter' and '50g butter'. Merge them into one line with the total you'd buy.\n"
        "2. Amounts nobody buys: herbs in cups or tablespoons become bunches, part-packets become whole ones.\n"
        "3. Items in the wrong section.\n"
        "Only return what changes; an item that's fine is left out. Each id may appear in at most one change.\n\n"
        "The list, one item per line as id | section | item:\n"
        + "\n".join(f"{i['id']} | {i['category']} | {i['text']}" for i in items),
        "tidy_list", "Return the changes to make.", TIDY_SCHEMA, max_tokens=2000, quick=True,
    )


def categorise_ingredients(names: list[str], aisles: list[str]) -> dict[int, str]:
    """{index: aisle} for each ingredient name."""
    schema = {
        "type": "object",
        "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {
            "i": {"type": "integer", "description": "The ingredient's number from the list"},
            "aisle": {"type": "string", "enum": aisles}}, "required": ["i", "aisle"]}}},
        "required": ["items"],
    }
    out = call_tool(
        "You sort recipe ingredients into the supermarket aisle an Australian shopper would find them in "
        "(Woolworths or Coles). Fresh herbs are Fruit & Veg; dried herbs and spices are Herbs & Spices; tinned, "
        "jarred and dry goods, oils, sauces and stock are Pantry; deli meats are Meat & Seafood; drinks for the recipe "
        "such as wine or beer are Drinks; foil, baking paper and skewers are Household. Use Other only if nothing fits.",
        "Put every ingredient in an aisle:\n" + "\n".join(f"{i}. {n}" for i, n in enumerate(names)),
        "sort_ingredients", "Report the aisle for each ingredient.", schema, max_tokens=60 + 25 * len(names),
    )
    return {int(x["i"]): x["aisle"] for x in out.get("items", []) if isinstance(x, dict) and "i" in x}


# ---------------------------------------------------------------- finding real recipes on the web

FIND_SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "The recipe page itself, not a search or category page"},
                    "title": {"type": "string"},
                    "site": {"type": "string", "description": "Site name, e.g. RecipeTin Eats"},
                    "why": {"type": "string", "description": "Under 15 words on why this one suits the family"},
                },
                "required": ["url", "title"],
            },
        }
    },
    "required": ["results"],
}


def find_recipes(query: str, description: str, prefs: dict, count: int = 4) -> list[dict]:
    """Search the web (Claude's server-side web search) for real, tested recipe pages."""
    tz = os.environ.get("TZ") or "Australia/Adelaide"
    tools = [
        {"type": "web_search_20250305", "name": "web_search", "max_uses": 3,
         "user_location": {"type": "approximate", "country": "AU", "timezone": tz}},
        {"name": "report_recipes", "description": "Report the recipe pages you found.", "input_schema": FIND_SCHEMA},
    ]
    taste = {k: prefs.get(k) for k in ("dietary", "dislikes", "likes", "max_weeknight_mins") if prefs.get(k)}
    system = (
        "You find real, tested recipes on the web for an Australian family. Prefer well-known recipe sites with full "
        "ingredient lists and method on the page (e.g. RecipeTin Eats, taste.com.au, BBC Good Food, delicious.com.au, "
        "SBS Food, Serious Eats, Woolworths or Coles recipes, Bon Appetit, NYT Cooking only if free). Avoid roundups, "
        "listicles, video-only posts, forums and paywalled pages. Every URL must be a single recipe page you saw in the "
        "search results; never make one up. When done, call report_recipes exactly once."
    )
    prompt = (f"Find {count} different recipes for: {query}\n{description or ''}\n"
              f"Family preferences: {json.dumps(taste)}\nGive a mix of sites where you can.")
    messages = [{"role": "user", "content": prompt}]
    seen: dict[str, dict] = {}  # search results by URL, as a fallback
    nudged = False
    for _ in range(5):
        try:
            resp = _create("find_recipes", True, max_tokens=4000, system=system, tools=tools,
                           tool_choice={"type": "auto"}, messages=messages)
        except anthropic.APIStatusError as e:
            msg = getattr(e, "message", str(e))
            if "web search" in str(msg).lower() and "not enabled" in str(msg).lower():
                raise AIError("Web search is turned off for your Anthropic organisation. Turn it on in the Claude Console (Settings → Privacy), then try again.") from e
            raise AIError(f"Claude API error {e.status_code}: {msg}") from e
        except anthropic.APIError as e:
            raise AIError(f"Claude API error: {e}") from e
        for block in resp.content:
            if block.type == "web_search_tool_result" and isinstance(block.content, list):
                for r in block.content:
                    if getattr(r, "url", None) and r.url not in seen:
                        seen[r.url] = {"url": r.url, "title": getattr(r, "title", "") or r.url}
        for block in resp.content:
            if block.type == "tool_use" and block.name == "report_recipes":
                return [r for r in block.input.get("results", []) if str(r.get("url", "")).startswith("http")][:count + 2]
        content = [b.model_dump(exclude_none=True) for b in resp.content]
        messages = messages + [{"role": "assistant", "content": content}]
        if resp.stop_reason == "pause_turn":
            continue  # the search is still going: send the turn back to let it finish
        if nudged:
            break
        nudged = True
        messages.append({"role": "user", "content": "Now call report_recipes with the best recipe pages you found."})
    return list(seen.values())[:count]
