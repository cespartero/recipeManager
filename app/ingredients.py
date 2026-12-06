"""Turn free-text ingredient lines into (qty, unit, name) so they can be
scaled, merged and grouped into supermarket sections."""
import math
import re
from fractions import Fraction

UNICODE_FRACTIONS = {
    "½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4", "¾": "3/4", "⅕": "1/5",
    "⅖": "2/5", "⅗": "3/5", "⅘": "4/5", "⅙": "1/6", "⅚": "5/6", "⅛": "1/8",
    "⅜": "3/8", "⅝": "5/8", "⅞": "7/8", "⁄": "/",
}

# alias -> canonical unit
UNITS = {
    "g": "g", "gm": "g", "gms": "g", "gram": "g", "grams": "g", "gr": "g",
    "kg": "kg", "kgs": "kg", "kilo": "kg", "kilos": "kg", "kilogram": "kg", "kilograms": "kg",
    "ml": "ml", "mls": "ml", "millilitre": "ml", "millilitres": "ml", "milliliter": "ml", "milliliters": "ml",
    "l": "l", "litre": "l", "litres": "l", "liter": "l", "liters": "l", "lt": "l",
    "tsp": "tsp", "tsps": "tsp", "teaspoon": "tsp", "teaspoons": "tsp", "t": "tsp",
    "tbsp": "tbsp", "tbsps": "tbsp", "tbs": "tbsp", "tablespoon": "tbsp", "tablespoons": "tbsp", "tbl": "tbsp", "T": "tbsp",
    "cup": "cup", "cups": "cup", "c": "cup",
    "oz": "oz", "ounce": "oz", "ounces": "oz",
    "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb",
    "clove": "clove", "cloves": "clove",
    "can": "can", "cans": "can", "tin": "can", "tins": "can",
    "bunch": "bunch", "bunches": "bunch",
    "handful": "handful", "handfuls": "handful",
    "pinch": "pinch", "pinches": "pinch",
    "slice": "slice", "slices": "slice",
    "packet": "packet", "packets": "packet", "pkt": "packet", "pkts": "packet", "pack": "packet", "packs": "packet",
    "sprig": "sprig", "sprigs": "sprig",
    "stalk": "stalk", "stalks": "stalk",
    "head": "head", "heads": "head",
    "jar": "jar", "jars": "jar",
    "bottle": "bottle", "bottles": "bottle",
    "sheet": "sheet", "sheets": "sheet",
    "fillet": "fillet", "fillets": "fillet",
    "rasher": "rasher", "rashers": "rasher",
    "piece": "piece", "pieces": "piece",
    "dash": "dash", "splash": "dash",
}
# Units we convert to a base for merging
TO_BASE = {"kg": ("g", 1000), "l": ("ml", 1000)}

PREP_WORDS = {
    "chopped", "finely", "roughly", "diced", "sliced", "thinly", "minced", "crushed",
    "grated", "fresh", "freshly", "large", "small", "medium", "peeled", "trimmed",
    "halved", "quartered", "shredded", "torn", "cooked", "uncooked", "raw", "ground",
    "softened", "melted", "beaten", "lightly", "packed", "extra", "optional",
    "to", "taste", "serve", "for", "serving", "about", "approx", "approximately",
    "of", "plus", "more", "boneless", "skinless", "x", "frozen", "dried", "rinsed", "drained",
}
# a few words that should keep their 's'
KEEP_S = {"hummus", "couscous", "asparagus", "molasses", "swiss", "brussels", "lentils", "oats", "chips", "greens", "noodles", "peas", "beans", "chickpeas"}

CATEGORIES = [
    ("Fruit & Veg", [
        "onion", "garlic", "tomato", "potato", "carrot", "celery", "capsicum", "pepper bell", "lettuce",
        "spinach", "kale", "cucumber", "zucchini", "eggplant", "broccoli", "cauliflower", "cabbage",
        "mushroom", "avocado", "lemon", "lime", "orange", "apple", "banana", "berries", "strawberr",
        "blueberr", "grape", "pear", "mango", "pineapple", "ginger", "chilli", "chili", "coriander",
        "cilantro", "parsley", "basil", "mint", "thyme", "rosemary", "dill", "chive", "spring onion",
        "shallot", "leek", "pumpkin", "sweet potato", "corn", "bean sprout", "beans green", "green bean",
        "snow pea", "asparagus", "rocket", "salad", "herbs", "bok choy", "pak choy", "beetroot", "radish",
        "fennel", "squash", "lemongrass", "peas", "edamame",
    ]),
    ("Meat & Seafood", [
        "chicken", "beef", "mince", "pork", "lamb", "bacon", "ham", "sausage", "steak", "prawn",
        "shrimp", "salmon", "fish", "tuna", "barramundi", "snapper", "turkey", "chorizo", "prosciutto",
        "salami", "veal", "duck", "squid", "calamari", "mussel", "scallop", "thigh", "breast", "fillet",
    ]),
    ("Dairy & Eggs", [
        "milk", "cheese", "cheddar", "parmesan", "mozzarella", "feta", "haloumi", "halloumi", "ricotta",
        "butter", "cream", "yoghurt", "yogurt", "egg", "sour cream", "creme fraiche", "mascarpone", "custard",
    ]),
    ("Bakery", ["bread", "roll", "bun", "wrap", "tortilla", "pita", "naan", "baguette", "croissant", "brioche", "sourdough"]),
    ("Frozen", ["frozen", "ice cream", "peas frozen"]),
    ("Herbs & Spices", [
        "salt", "pepper", "cumin", "paprika", "turmeric", "cinnamon", "nutmeg", "oregano", "chilli flakes",
        "chili powder", "curry powder", "garam masala", "coriander ground", "spice", "bay leaf", "bay leaves",
        "cayenne", "clove ground", "cardamom", "allspice", "mixed herbs", "italian herbs", "five spice", "seasoning", "stock cube",
    ]),
    ("Pantry", [
        "flour", "sugar", "rice", "pasta", "spaghetti", "penne", "noodle", "oil", "vinegar", "soy sauce",
        "fish sauce", "oyster sauce", "stock", "broth", "tomato paste", "passata", "tinned", "canned",
        "beans", "chickpea", "lentil", "coconut milk", "coconut cream", "honey", "maple", "mustard",
        "mayonnaise", "ketchup", "tomato sauce", "sauce", "baking powder", "baking soda", "bicarb",
        "yeast", "vanilla", "cocoa", "chocolate", "oats", "nuts", "almond", "cashew", "peanut", "sesame",
        "breadcrumb", "panko", "cornflour", "cornstarch", "couscous", "quinoa", "stock powder", "curry paste",
        "jam", "cereal", "crackers", "tahini", "sriracha", "hoisin", "worcestershire", "wine", "cous cous",
    ]),
]
CATEGORY_ORDER = ["Fruit & Veg", "Meat & Seafood", "Dairy & Eggs", "Bakery", "Pantry", "Herbs & Spices", "Frozen", "Drinks", "Household", "Other"]

NUM = r"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?)"
QTY_RE = re.compile(rf"^({NUM})(?:\s*(?:-|–|to)\s*({NUM}))?\s*")


def _num(s: str) -> float:
    s = s.strip()
    if " " in s:
        whole, frac = s.split(None, 1)
        return float(whole) + float(Fraction(frac))
    return float(Fraction(s))


def _normalise(line: str) -> str:
    for k, v in UNICODE_FRACTIONS.items():
        line = re.sub(rf"(\d){k}", rf"\1 {v}", line)
        line = line.replace(k, v)
    line = re.sub(r"^[\s\-•*·▢□☐]+", "", line)
    return re.sub(r"\s+", " ", line).strip()


def make_key(name: str) -> str:
    n = name.lower()
    n = re.sub(r"\(.*?\)", " ", n)
    n = re.sub(r"\b\d+(?:\.\d+)?\s*(?:g|kg|ml|l|oz|lb)\b", " ", n)
    n = n.split(",")[0]
    n = re.sub(r"[^a-z\s]", " ", n)
    words = [w for w in n.split() if w not in PREP_WORDS and w != "and" and w != "or"]
    out = []
    for w in words:
        if w in KEEP_S:
            out.append(w)
        elif w.endswith("ies") and len(w) > 4:
            out.append(w[:-3] + "y")
        elif w.endswith("oes") and len(w) > 4:
            out.append(w[:-2])
        elif w.endswith("s") and not w.endswith("ss") and len(w) > 3:
            out.append(w[:-1])
        else:
            out.append(w)
    return " ".join(out).strip() or name.lower().strip()


def parse(line: str) -> dict:
    """'1 ½ cups plain flour, sifted' -> {qty: 1.5, unit: 'cup', name: 'plain flour'}"""
    original = line
    line = _pick_metric(_normalise(line))  # "1 lb / 500g mince" -> "500g mince"
    qty = None
    unit = None
    m = QTY_RE.match(line)
    rest = line
    if m:
        qty = _num(m.group(1))
        rest = line[m.end():]
        # "2 x 400g tins" -> qty 2, the size stays in the name
        if re.match(r"^[x×]\s", rest, re.I):
            rest = rest[2:].strip()
            unit = "x"
        else:
            um = re.match(r"^([A-Za-z]+)\.?(?=\s|$)", rest)
            if um:
                word = um.group(1)
                canon = UNITS.get(word) or UNITS.get(word.lower())
                # single-letter units only when attached or clearly a unit ("500g", "1 l")
                if canon and not (len(word) == 1 and word.lower() not in ("g", "l")):
                    unit = canon
                    rest = rest[um.end():].strip()
    rest = re.sub(r"^of\s+", "", rest, flags=re.I)
    name = rest
    while True:  # drop "(about 2 cups)", innermost brackets first so nested ones go too
        stripped = re.sub(r"\s*\([^()]*\)", "", name)
        if stripped == name:
            break
        name = stripped
    name = name.split(",")[0].split(" - ")[0]
    name = re.sub(r"\s+(?:to taste|to serve|for serving|for garnish|optional)\s*$", "", name, flags=re.I)
    name = name.strip(" .;:-") or rest.strip() or original.strip()
    if unit in TO_BASE and qty is not None:
        base, factor = TO_BASE[unit]
        qty, unit = qty * factor, base
    return {"qty": qty, "unit": unit, "name": name, "key": make_key(name), "original": original.strip()}


def categorise(key: str) -> str:
    k = " " + key.lower() + " "
    # specific overrides before generic matching
    if "frozen" in k:
        return "Frozen"
    if re.search(r"\b(black|white) pepper\b|\bpeppercorn", k) or k.strip() in ("pepper", "salt", "salt pepper"):
        return "Herbs & Spices"
    if re.search(r"\b(ground|powder|dried)\b", k) and not re.search(r"\b(beef|pork|chicken|lamb|turkey|almond)\b", k):
        return "Herbs & Spices"
    if re.search(r"\b(stock|broth|paste|sauce|tinned|canned|cans?|tins?|passata|puree|dressing|mayonnaise|mayo|vinegar|jarred|jar)\b", k):
        return "Pantry"
    for cat, words in CATEGORIES:
        for w in words:
            if re.search(r"\b" + re.escape(w), k):
                return cat
    return "Other"


def scale(qty: float | None, factor: float) -> float | None:
    return None if qty is None else qty * factor


def fmt_qty(qty: float | None) -> str:
    if qty is None:
        return ""
    if abs(qty - round(qty)) < 0.01:
        return str(int(round(qty)))
    whole = int(qty)
    frac = Fraction(qty - whole).limit_denominator(8)
    if frac.denominator in (2, 3, 4, 8) and abs(float(frac) - (qty - whole)) < 0.02:
        return (f"{whole} " if whole else "") + f"{frac.numerator}/{frac.denominator}"
    return f"{qty:.1f}".rstrip("0").rstrip(".")


def display(qty: float | None, unit: str | None, name: str) -> str:
    if unit == "g" and qty and qty >= 1000:
        qty, unit = qty / 1000, "kg"
    if unit == "ml" and qty and qty >= 1000:
        qty, unit = qty / 1000, "L"
    parts = []
    q = fmt_qty(qty)
    if q:
        parts.append(q)
    if unit == "x":
        parts.append("x")
    elif unit:
        glued = unit in ("g", "kg", "ml", "L")
        if glued and parts:
            parts[-1] += unit
        else:
            plural = qty and qty > 1 and unit in ("cup", "can", "clove", "bunch", "slice", "packet", "sprig", "stalk", "jar", "sheet", "fillet", "rasher", "piece", "head")
            parts.append(unit + ("es" if unit.endswith(("ch", "sh")) else "s") if plural else unit)
    parts.append(name)
    return " ".join(parts)


# --- tidying imported lines ---------------------------------------------------------------------------------
# Many recipe sites (WP Recipe Maker, e.g. RecipeTin Eats) publish each ingredient as amount / unit / name / notes
# and the page data glues the notes on in brackets: "5 garlic cloves (, peeled and smashed (Note 2a))".
# Their numbered notes aren't imported, so references to them are dropped too.

METRIC = {"g", "kg", "ml", "l"}
_UNIT_WORD = r"[A-Za-z]+\.?"
_DUAL_RE = re.compile(rf"^({NUM})\s*({_UNIT_WORD})\s*/\s*({NUM})\s*({_UNIT_WORD})(?=\s|$)")
_NOTE_RE = re.compile(r"\s*(?:[-–,;]\s*)?(?:\bsee\s+)?\bNotes?\s+\d+[a-z]?\b(?:\s+(?:for|re)\b[^,;()]*)?", re.I)


def _unit_of(word: str) -> str | None:
    word = word.rstrip(".")
    return UNITS.get(word) or UNITS.get(word.lower())


def _pick_metric(line: str) -> str:
    """'2 kg / 4 lb beef' -> '2 kg beef'; '1 lb / 500g mince' -> '500g mince'."""
    m = _DUAL_RE.match(line)
    if not m:
        return line
    u1, u2 = _unit_of(m.group(2)), _unit_of(m.group(4))
    if not u1 or not u2:
        return line
    keep = (m.group(3), m.group(4)) if (u2 in METRIC and u1 not in METRIC) else (m.group(1), m.group(2))
    sep = "" if _unit_of(keep[1]) in METRIC else " "
    return f"{keep[0]}{sep}{keep[1]}" + line[m.end():]


def _unwrap(text: str) -> str:
    """Top-level bracket groups that hold a glued-on note become plain text: '(, minced)' -> ', minced',
    '((large), diced)' -> '(large), diced'; empty brackets go."""
    out, i = [], 0
    while i < len(text):
        if text[i] != "(":
            out.append(text[i]); i += 1; continue
        depth, j = 0, i
        while j < len(text):
            depth += {"(": 1, ")": -1}.get(text[j], 0)
            if depth == 0:
                break
            j += 1
        if depth:  # unbalanced: leave the rest alone
            out.append(text[i:]); break
        inner = text[i + 1:j].strip()
        if not inner:
            pass
        elif inner.startswith(","):
            out.append(", " + inner[1:].strip())
        elif inner.startswith("(") and _unwrap(inner) != inner[1:]:
            out.append(" " + inner)
        else:
            out.append("(" + inner + ")")
        i = j + 1
    return "".join(out)


def drop_note_refs(text: str) -> str:
    """'(1 can, Note 3)' -> '(1 can)'; 'or other steak - see Note 1' -> 'or other steak'."""
    t = _NOTE_RE.sub("", text or "")
    t = re.sub(r"\(\s*\)", "", t)
    t = re.sub(r"\(\s*[,;]\s*", "(", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def tidy_line(line: str) -> str:
    """Clean an ingredient line as imported from a web page. Safe to run more than once."""
    if not line:
        return line
    t = re.sub(r"\s+", " ", line).strip()
    t = drop_note_refs(t)
    for _ in range(3):  # nested glued notes unwrap one level at a time
        u = _unwrap(t)
        if u == t:
            break
        t = u
    t = _pick_metric(t)
    t = re.sub(r"\s*,\s*\((?=[^)]*\)\s*$)", " (", t)  # "mozzarella, (shredded)" -> "mozzarella (shredded)"
    t = re.sub(r"\s+,", ",", t)
    t = re.sub(r",\s*,+", ",", t)
    t = re.sub(r",(?=\S)", ", ", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip(" ,;")


def tidy_description(text: str | None) -> str | None:
    if not text:
        return text
    t = re.sub(r"^\s*(?:recipe\s+)?video\s+(?:above|below)[.!]?\s*", "", text, flags=re.I)
    t = re.sub(r"^\s*jump to recipe\s*", "", t, flags=re.I)
    return t.strip() or None


# --- shopping amounts ----------------------------------------------------------------------------------------
# Scaling a recipe for the household gives exact amounts ("1 7/8 carrots", "281 1/4g"); the list shows what you'd buy.
# Stored amounts stay exact, so merging several recipes stays accurate; only the shown amount is rounded up.
_SPOON_UNITS = {"tsp", "tbsp", "cup", "oz", "lb", "pinch", "dash"}


def buyable(qty: float | None, unit: str | None) -> float | None:
    if qty is None or qty <= 0:
        return qty
    eps = 1e-6
    if unit in ("g", "ml"):
        step = 5 if qty < 250 else 10 if qty < 1000 else 100
        return math.ceil(qty / step - eps) * step
    if unit in _SPOON_UNITS:
        return max(0.25, math.ceil(qty * 4 - 0.1) / 4)  # nearest quarter, up
    # things you buy whole: a carrot, a garlic clove, a can, a bunch, an egg
    return max(1, math.ceil(qty - 0.1))


# --- pantry staples -------------------------------------------------------------------------------------------
# "cooking/kosher salt" is the family's salt and "extra virgin olive oil" its olive oil; "self-raising flour" isn't plain flour.
STAPLE_DESCRIPTORS = {"cooking", "kosher", "sea", "table", "fine", "flaked", "flake", "rock", "iodised", "iodized",
                      "plain", "all", "purpose", "extra", "virgin", "light", "cold", "pressed", "black", "white",
                      "cracked", "freshly", "ground", "tap", "warm", "hot", "boiling", "cold"}


def is_staple(key: str, staples: list[str]) -> bool:
    words = set(key.split())
    if not words:
        return False
    for s in staples:
        sw = set(s.split())
        if not sw:
            continue
        if words == sw:
            return True
        small, big = (words, sw) if len(words) < len(sw) else (sw, words)
        if small and small <= big and (big - small) <= STAPLE_DESCRIPTORS:
            return True
    return False
