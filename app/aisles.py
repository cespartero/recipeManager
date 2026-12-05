"""Which supermarket aisle each ingredient is found in.

One shared table for everyone: an ingredient is in the same aisle whichever family cooks it. Claude decides the
aisle the first time an ingredient is seen; after that the answer is remembered, so each ingredient is only asked
about once. When someone moves an item to another aisle on their shopping list, that wins from then on.
Without AI, the built-in keyword guess is used."""
import logging
import re
import threading

from . import ai, db
from . import ingredients as ing

log = logging.getLogger("mealplanner.aisles")
_lock = threading.Lock()
BATCH = 80


def is_heading(line: str) -> bool:
    """'For the sauce:' and similar lines group a recipe's ingredients; they're not something to buy."""
    s = (line or "").strip()
    return not s or (s.endswith(":") and len(s) < 60)


def _key(name: str) -> str:
    return ing.make_key(name)


def known(keys: list[str]) -> dict[str, str]:
    keys = list(dict.fromkeys(k for k in keys if k))
    out = {}
    for i in range(0, len(keys), 500):
        part = keys[i:i + 500]
        for r in db.all_rows(f"SELECT key, category FROM ingredient_aisles WHERE key IN ({','.join('?' * len(part))})", tuple(part)):
            out[r["key"]] = r["category"]
    return out


def lookup(name: str) -> str:
    """The aisle for an ingredient name: remembered answer first, otherwise the keyword guess."""
    k = _key(name)
    return known([k]).get(k) or ing.categorise(name)


def for_lines(lines: list[str]) -> list[str | None]:
    """Aisle per recipe line, in order; None for headings."""
    parsed = [None if is_heading(l) else ing.parse(l) for l in lines]
    found = known([p["key"] for p in parsed if p])
    return [None if not p else (found.get(p["key"]) or ing.categorise(p["name"])) for p in parsed]


def remember(name_or_key: str, category: str, source: str = "user", is_key: bool = False):
    if category not in ing.CATEGORY_ORDER:
        return
    k = name_or_key if is_key else _key(name_or_key)
    if not k:
        return
    # a person's choice always wins; the AI never overwrites one
    db.execute(
        "INSERT INTO ingredient_aisles(key, category, source, updated_at) VALUES(?,?,?,?) "
        "ON CONFLICT(key) DO UPDATE SET category = excluded.category, source = excluded.source, updated_at = excluded.updated_at "
        "WHERE ingredient_aisles.source != 'user' OR excluded.source = 'user'",
        (k, category, source, db.now()))


def ensure(names: list[str]) -> int:
    """Ask Claude about any ingredients not seen before. Returns how many were newly placed."""
    if not ai.configured():
        return 0
    by_key = {}
    for n in names:
        if n and n.strip():
            by_key.setdefault(_key(n), n.strip())
    with _lock:
        todo = [(k, n) for k, n in by_key.items() if k not in known(list(by_key))]
        done = 0
        for i in range(0, len(todo), BATCH):
            part = todo[i:i + BATCH]
            try:
                got = ai.categorise_ingredients([n for _, n in part], ing.CATEGORY_ORDER)
            except Exception as e:  # never block a save on this; the keyword guess still shows
                log.warning("Couldn't sort ingredients into aisles: %s", e)
                return done
            for idx, (k, n) in enumerate(part):
                cat = got.get(idx)
                if cat not in ing.CATEGORY_ORDER or cat == "Other":
                    cat = ing.categorise(n)
                remember(k, cat, "ai", is_key=True)
                # lines already on shopping lists move to the right aisle too
                db.execute("UPDATE shopping_items SET category = ? WHERE key = ? AND checked = 0", (cat, k))
                done += 1
        return done


def ensure_lines(lines: list[str]) -> int:
    return ensure([ing.parse(l)["name"] for l in lines if not is_heading(l)])


def ensure_later(lines: list[str]):
    threading.Thread(target=ensure_lines, args=(list(lines),), daemon=True).start()


def sort_library():
    """Every ingredient in every recipe, sorted into aisles. Only new ingredients cost an AI call, so this is cheap
    to run at each start."""
    if not ai.configured():
        return
    lines = [l for r in db.all_rows("SELECT ingredients FROM recipes") for l in r["ingredients"]]
    lines += [r["name"] for r in db.all_rows("SELECT name FROM shopping_items WHERE checked = 0")]
    n = ensure_lines(lines)
    if n:
        log.info("Sorted %d ingredients into supermarket aisles", n)
