"""Claude API calls. Every call forces a tool so we always get structured JSON back."""
import json
import os

import anthropic

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
_client = None


class AIError(Exception):
    pass


def configured() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def client() -> anthropic.Anthropic:
    global _client
    if not configured():
        raise AIError("AI is not set up: add ANTHROPIC_API_KEY to the container's environment.")
    if _client is None:
        _client = anthropic.Anthropic(timeout=120, max_retries=2)
    return _client


def call_tool(system: str, prompt: str, tool_name: str, description: str, schema: dict, max_tokens=8000) -> dict:
    try:
        resp = client().messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            tools=[{"name": tool_name, "description": description, "input_schema": schema}],
            tool_choice={"type": "tool", "name": tool_name},
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.APIStatusError as e:
        raise AIError(f"Claude API error {e.status_code}: {getattr(e, 'message', str(e))}") from e
    except anthropic.APIError as e:
        raise AIError(f"Claude API error: {e}") from e
    for block in resp.content:
        if block.type == "tool_use":
            return block.input
    raise AIError("Claude did not return a structured answer.")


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


def extract_recipe(page_text: str, url: str | None = None) -> dict:
    src = f"Source URL: {url}\n\n" if url else ""
    return call_tool(
        RECIPE_SYSTEM + " Extract the recipe exactly as written; do not invent ingredients or steps. "
        "If there is no recipe in the text, return title 'NO_RECIPE' with empty lists.",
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
    try:
        resp = client().messages.create(
            model=MODEL, max_tokens=8000, system=RECIPE_SYSTEM,
            tools=[{"name": "save_recipe", "description": "Save the recipe.", "input_schema": RECIPE_SCHEMA}],
            tool_choice={"type": "tool", "name": "save_recipe"},
            messages=[{"role": "user", "content": content}],
        )
    except anthropic.APIStatusError as e:
        raise AIError(f"Claude API error {e.status_code}: {getattr(e, 'message', str(e))}") from e
    except anthropic.APIError as e:
        raise AIError(f"Claude API error: {e}") from e
    for block in resp.content:
        if block.type == "tool_use":
            return block.input
    raise AIError("Claude did not return a structured answer.")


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


def suggest(slots: list[dict], prefs: dict, library: list[dict], history: list[dict], planned: list[dict], extra: str, mode: str, options: int = 1) -> dict:
    mode_text = {
        "library": "Only use recipes from the library (recipe_id must be set).",
        "new": "Suggest new dishes the family has not had (recipe_id null).",
    }.get(mode, "Mix it up: mostly library favourites the family rates well and has not had recently, plus one or two new ideas (recipe_id null) to try.")
    prompt = f"""Plan meals for these empty slots:
{json.dumps(slots)}

Household preferences:
{json.dumps(prefs, indent=1)}

Recipe library (id, title, tags, rating out of 5, times cooked, last cooked, total minutes):
{json.dumps(library)}

Recent history, newest first (date, meal, title, rating if given, status):
{json.dumps(history)}

Already planned around these dates (keep variety against these):
{json.dumps(planned)}

{mode_text}
Rules: {"one suggestion per slot." if options == 1 else f"give {options} clearly different options for each slot (different proteins/cuisines)."} Avoid repeating a dish eaten in the last 2 weeks or the same main protein two nights running.
Respect dislikes and dietary needs strictly. Prefer quick meals on the household's busy nights.
{('Extra request from the user: ' + extra) if extra else ''}"""
    return call_tool(
        "You are a family meal planner for an Australian household. Be practical and varied.",
        prompt, "propose_meals", "Propose a meal for each slot.", SUGGEST_SCHEMA, max_tokens=6000,
    )


TIDY_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "ids": {"type": "array", "items": {"type": "integer"}, "description": "IDs of the original items merged into this line"},
                    "text": {"type": "string", "description": "Shopping line, quantity first, e.g. '1.2kg chicken thighs'"},
                    "category": {"type": "string", "enum": ["Fruit & Veg", "Meat & Seafood", "Dairy & Eggs", "Bakery", "Pantry", "Herbs & Spices", "Frozen", "Drinks", "Household", "Other"]},
                },
                "required": ["ids", "text", "category"],
            },
        }
    },
    "required": ["items"],
}


def tidy_list(items: list[dict]) -> dict:
    return call_tool(
        "You tidy supermarket shopping lists for an Australian household.",
        "Merge duplicate items (combine quantities sensibly, convert units where needed, e.g. 3 x 1 tbsp butter + 50g butter -> 95g butter), "
        "round to what you'd actually buy where obvious, and put each in the right supermarket section. "
        "Every original id must appear in exactly one output item.\n\n" + json.dumps(items),
        "tidy_list", "Return the tidied list.", TIDY_SCHEMA, max_tokens=6000,
    )
