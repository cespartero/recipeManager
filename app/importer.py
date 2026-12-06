"""Import a recipe from a web page: structured data first (most recipe sites publish
schema.org Recipe markup), Claude as a fallback for pages without it."""
import re

import httpx
from bs4 import BeautifulSoup
from recipe_scrapers import scrape_html

from . import ai
from . import ingredients as ing

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-AU,en;q=0.9",
}


class ImportError_(Exception):
    pass


def _try(fn, default=None):
    try:
        v = fn()
        return v if v not in ("", [], None) else default
    except Exception:
        return default


def _int(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v) or None
    m = re.search(r"\d+", str(v))
    return int(m.group()) if m else None


def fetch(url: str, timeout: float = 25) -> str:
    try:
        r = httpx.get(url, headers=HEADERS, follow_redirects=True, timeout=timeout)
    except httpx.TimeoutException as e:
        raise ImportError_("That site took too long to answer. Try again, or paste the recipe text instead.") from e
    except httpx.HTTPError as e:
        raise ImportError_("Couldn't reach that site. Check the link, or paste the recipe text instead.") from e
    if r.status_code in (401, 403, 429):
        raise ImportError_("That site doesn't let the app read its pages. Copy the recipe from the page and paste it as text instead.")
    if r.status_code == 404:
        raise ImportError_("That page wasn't found. Check the link is right.")
    if r.status_code >= 400:
        raise ImportError_(f"That site gave an error ({r.status_code}). Try again later, or paste the recipe text instead.")
    return r.text


def clean_title(title: str | None) -> str | None:
    """'French Onion Chicken Pasta Bake Recipe | Woolworths' -> 'French Onion Chicken Pasta Bake'."""
    if not title:
        return title
    t = re.sub(r"\s+\|\s+[^|]{1,40}$", "", title.strip())  # " | Site name"
    t = re.sub(r"\s+recipe$", "", t, flags=re.I)
    return t.strip() or title.strip()


# "...coconut milk.Add the vegetables" -> two steps, when a site's method arrives as one block
_GLUED = re.compile(r"(?<=[A-Za-z0-9)]{2}[.!?])(?=[A-Z])")


def split_steps(steps: list[str]) -> list[str]:
    out = []
    for step in steps:
        out += [p.strip() for p in _GLUED.split(step) if p.strip()]
    return out


def ingredient_lines(s, ingredients: list[str]) -> list[str]:
    """The ingredient list with the site's group headings ('Sauce:') kept, when it has them."""
    groups = _try(s.ingredient_groups, []) or []
    if len(groups) < 2 or not any(g.purpose for g in groups) or sum(len(g.ingredients) for g in groups) != len(ingredients):
        return ingredients
    lines = []
    for g in groups:
        if g.purpose and g.purpose.strip():
            lines.append(g.purpose.strip().rstrip(":") + ":")
        lines += g.ingredients
    return lines


def from_structured(html: str, url: str) -> dict | None:
    s = _try(lambda: scrape_html(html, org_url=url, supported_only=False))
    if s is None:
        return None
    ingredients = _try(s.ingredients, [])
    if not ingredients:
        return None
    steps = _try(s.instructions_list, []) or [x for x in (_try(s.instructions, "") or "").split("\n") if x.strip()]
    steps = split_steps(steps)
    ingredients = ingredient_lines(s, ingredients)
    tags = []
    for f in (s.category, s.cuisine):
        v = _try(f)
        if v:
            tags += [t.strip().lower() for t in re.split(r",", v) if t.strip()]
    keywords = _try(s.keywords, []) if hasattr(s, "keywords") else []
    if isinstance(keywords, list):
        tags += [k.strip().lower() for k in keywords[:6] if k and len(k) < 25]
    return {
        "title": clean_title(_try(s.title, "Untitled recipe")),
        "description": ing.tidy_description(_try(s.description)),
        "image_url": _try(s.image),
        "servings": _int(_try(s.yields)),
        "prep_mins": _int(_try(s.prep_time)),
        "cook_mins": _int(_try(s.cook_time)),
        "total_mins": _int(_try(s.total_time)),
        "ingredients": [t for t in (ing.tidy_line(i) for i in ingredients) if t],
        "instructions": [t for t in (ing.drop_note_refs(re.sub(r"\s+", " ", x)) for x in steps) if t],
        "tags": list(dict.fromkeys(tags))[:8],
    }


def page_text(html: str) -> tuple[str, str | None]:
    soup = BeautifulSoup(html, "html.parser")
    og = soup.find("meta", property="og:image")
    image = og.get("content") if og else None
    for t in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe"]):
        t.decompose()
    text = re.sub(r"\n\s*\n+", "\n", soup.get_text("\n"))
    return text, image


def from_ai(text: str, url: str | None = None) -> dict:
    data = ai.extract_recipe(text, url)
    if data.get("title") == "NO_RECIPE" or not data.get("ingredients"):
        raise ImportError_("No recipe found in that content.")
    data["total_mins"] = (data.get("prep_mins") or 0) + (data.get("cook_mins") or 0) or None
    return data


def import_url(url: str) -> dict:
    html = fetch(url)
    data = from_structured(html, url)
    if data:
        data["imported_with"] = "page data"
    else:
        if not ai.configured():
            raise ImportError_("This page has no standard recipe data, and AI import isn't set up. Paste the recipe text instead, or add an API key.")
        text, image = page_text(html)
        data = from_ai(text, url)
        data["image_url"] = data.get("image_url") or image
        data["imported_with"] = "AI"
    data["source_url"] = url
    if not data.get("total_mins") and (data.get("prep_mins") or data.get("cook_mins")):
        data["total_mins"] = (data.get("prep_mins") or 0) + (data.get("cook_mins") or 0)
    return data
