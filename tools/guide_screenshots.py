"""Retake the pictures in the user guide (app/static/guide/*.webp).

Runs the real app on a throwaway database with a made-up household (the Taylor and Nguyen families), a stand-in
for the Claude API and a tiny local recipe website, then photographs each screen at phone size with Playwright.

    pip install playwright pillow pyotp httpx && playwright install chromium
    python3 tools/guide_screenshots.py

Nothing here touches real data or calls the real Claude API.
"""
import datetime
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx
import pyotp
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "static" / "guide"
APP, SITE, FAKE_AI = 8791, 8792, 8793
B = f"http://127.0.0.1:{APP}"
TODAY = datetime.date.today()


def day(n):
    return (TODAY + datetime.timedelta(days=n)).isoformat()


# ---------------------------------------------------------------- demo recipe website
SITE_RECIPES = {
    "/lemon-garlic-salmon": ("Lemon Garlic Salmon Traybake", 30, ["4 salmon fillets", "500g baby potatoes, halved", "1 bunch broccolini",
                              "2 lemons", "4 garlic cloves, crushed", "2 tbsp olive oil", "Fresh dill, to serve"]),
    "/one-pan-salmon": ("One-Pan Honey Soy Salmon", 25, ["4 salmon fillets", "3 tbsp soy sauce", "2 tbsp honey", "1 tbsp sesame oil",
                         "2 cups jasmine rice", "2 bok choy", "1 tsp sesame seeds"]),
    "/salmon-rice-bowls": ("Salmon Rice Bowls", 20, ["2 salmon fillets", "2 cups sushi rice", "1 avocado", "1 Lebanese cucumber",
                           "2 tbsp kewpie mayonnaise", "1 tbsp sriracha", "Nori sheets"]),
}


class SiteHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        r = SITE_RECIPES.get(self.path)
        if not r:
            self.send_response(404); self.end_headers(); return
        title, mins, ings = r
        ld = {"@context": "https://schema.org", "@type": "Recipe", "name": title, "recipeYield": "4", "totalTime": f"PT{mins}M",
              "recipeIngredient": ings, "recipeInstructions": [{"@type": "HowToStep", "text": "Prepare everything."},
                                                               {"@type": "HowToStep", "text": "Cook until done."}]}
        body = f'<html><head><script type="application/ld+json">{json.dumps(ld)}</script></head><body>{title}</body></html>'.encode()
        self.send_response(200); self.send_header("content-type", "text/html"); self.end_headers(); self.wfile.write(body)

    def log_message(self, *a):
        pass


# ---------------------------------------------------------------- stand-in for the Claude API
IDEAS = [("Crispy fish tacos with lime slaw", "Panko-crumbed fish, crunchy cabbage slaw and a squeeze of lime."),
         ("Salmon with lemon and garlic", "Oven-baked salmon with potatoes and greens, all on one tray."),
         ("Pork and ginger san choy bow", "Savoury pork mince in crisp lettuce cups, ready in 20 minutes."),
         ("Pumpkin and ricotta pasta bake", "Creamy roast pumpkin, spinach and a golden cheesy top."),
         ("Greek lemon chicken", "Chicken thighs roasted with lemon, oregano and potatoes.")]


class AIHandler(BaseHTTPRequestHandler):
    n = 0

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        names = [t["name"] for t in body["tools"]]
        msg = body["messages"][0]["content"]
        msg = msg if isinstance(msg, str) else "\n".join(b.get("text", "") for b in msg if isinstance(b, dict))
        if "propose_meals" in names:
            slots = json.loads(re.search(r"slots:\n(\[.*?\])\n", msg, re.S).group(1))
            lib = re.findall(r'"id": (\d+), "title": "([^"]+)"', msg)
            out = []
            for i, s in enumerate(slots):
                if lib and i % 2 == 0 and "ONLY suggest NEW" not in msg:
                    rid, title = lib[i % len(lib)]
                    out.append({"date": s["date"], "meal": s["meal"], "recipe_id": int(rid), "title": title,
                                "reason": "Rated 5 stars and not had for three weeks"})
                else:
                    t, d = IDEAS[AIHandler.n % len(IDEAS)]; AIHandler.n += 1
                    out.append({"date": s["date"], "meal": s["meal"], "recipe_id": None, "title": t, "description": d,
                                "reason": "Something new to try, quick for a weeknight"})
            inp, name = {"suggestions": out, "summary": "A good mix of favourites and a couple of new dishes. Quick meals on your busy nights."}, "propose_meals"
        elif "report_recipes" in names:
            base = f"http://127.0.0.1:{SITE}"
            inp = {"results": [
                {"url": base + "/lemon-garlic-salmon", "title": "Lemon Garlic Salmon Traybake", "site": "Weeknight Eats", "why": "One tray, 30 minutes, kid-friendly"},
                {"url": base + "/one-pan-salmon", "title": "One-Pan Honey Soy Salmon", "site": "Home Cook Kitchen", "why": "Sweet and savoury, great with rice"},
                {"url": base + "/salmon-rice-bowls", "title": "Salmon Rice Bowls", "site": "Fresh & Simple", "why": "Build-your-own bowls"}]}
            name = "report_recipes"
        else:
            inp, name = {"title": "X", "ingredients": ["1 egg"], "instructions": ["Cook"]}, names[0]
        resp = {"id": "m", "type": "message", "role": "assistant", "model": body["model"], "stop_reason": "tool_use", "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1}, "content": [{"type": "tool_use", "id": "t", "name": name, "input": inp}]}
        b = json.dumps(resp).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def log_message(self, *a):
        pass


# ---------------------------------------------------------------- demo household
RECIPES = [
    ("Spaghetti bolognese", 4, 15, 45, ["italian", "beef", "family favourite"], 5, True,
     ["500g beef mince", "1 brown onion, diced", "2 garlic cloves", "1 carrot, grated", "2 x 400g cans diced tomatoes", "2 tbsp tomato paste", "400g spaghetti", "Parmesan, to serve"]),
    ("Chicken and veg stir fry", 4, 15, 12, ["asian", "chicken", "quick"], 4, False,
     ["600g chicken thighs, sliced", "1 head broccoli", "1 red capsicum", "3 tbsp soy sauce", "2 tbsp oyster sauce", "2 cups jasmine rice"]),
    ("Beef tacos", 4, 10, 15, ["mexican", "beef", "kids love it"], 5, True,
     ["500g beef mince", "1 packet taco seasoning", "8 taco shells", "1 iceberg lettuce", "2 tomatoes", "1 cup grated cheddar", "1 avocado"]),
    ("Haloumi and roast veg traybake", 4, 15, 35, ["vegetarian", "traybake"], 4, False,
     ["250g haloumi", "1 sweet potato", "1 red onion", "1 zucchini", "400g can chickpeas", "2 tbsp olive oil", "1 lemon"]),
    ("Homemade pizza", 4, 20, 15, ["italian", "friday"], 5, True,
     ["4 pizza bases", "1/2 cup passata", "2 cups grated mozzarella", "100g sliced ham", "1 cup pineapple pieces"]),
    ("Thai green chicken curry", 4, 10, 20, ["thai", "chicken", "curry"], 4, False,
     ["600g chicken thighs", "2 tbsp green curry paste", "400ml can coconut milk", "1 cup green beans", "1 tbsp fish sauce", "2 cups jasmine rice"]),
]
NGUYEN_RECIPES = [
    ("Beef pho", 4, 20, 180, ["vietnamese", "soup"], ["1kg beef bones", "300g beef sirloin, thinly sliced", "400g rice noodles", "1 onion", "1 knob ginger", "2 star anise", "Bean sprouts, to serve"],
     ["Char the onion and ginger.", "Simmer the bones with spices for 3 hours.", "Pour over noodles and raw beef slices."]),
]


_last_step = {}


def code(secret):
    """A fresh code: the app refuses a code that's already been used, so wait for the next one if needed."""
    key = secret.replace(" ", "")
    while int(time.time()) // 30 == _last_step.get(key):
        time.sleep(0.5)
    _last_step[key] = int(time.time()) // 30
    return pyotp.TOTP(key).now()


def shoot(page, name, full=False):
    png = page.screenshot(full_page=full)
    img = Image.open(io.BytesIO(png)).convert("RGB")
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / f"{name}.webp", "WEBP", quality=78, method=6)
    print(f"  {name}.webp  {img.size[0]}x{img.size[1]}  {(OUT / f'{name}.webp').stat().st_size // 1024} KB")


def main():
    for h, port in ((SiteHandler, SITE), (AIHandler, FAKE_AI)):
        threading.Thread(target=HTTPServer(("127.0.0.1", port), h).serve_forever, daemon=True).start()
    tmp = tempfile.mkdtemp()
    env = {**os.environ, "DB_PATH": f"{tmp}/demo.db", "ANTHROPIC_API_KEY": "demo", "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{FAKE_AI}",
           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost", "PUBLIC_URL": "https://meals.example.com", "TZ": "Australia/Adelaide"}
    log = open(f"{tmp}/app.log", "w")
    app = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(APP)], cwd=ROOT, env=env, stdout=log, stderr=log)
    try:
        for _ in range(50):
            try:
                httpx.get(B + "/api/status"); break
            except httpx.HTTPError:
                time.sleep(0.2)
        setup = re.search(r"([0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4})", open(f"{tmp}/app.log").read()).group(1)
        c = httpx.Client(base_url=B, timeout=30)
        en = c.post("/api/auth/setup", json={"setup_code": setup, "username": "jamie", "display_name": "Jamie", "family_name": "Taylor family"}).json()
        c.post("/api/auth/setup/confirm", json={"setup_code": setup, "username": "jamie", "code": code(en["secret"])})
        c.put("/api/preferences", json={"household_size": 4, "likes": "tacos, curries, anything with haloumi", "dislikes": "mushrooms, very spicy food",
                                         "cuisines": "Italian, Thai, Mexican, Filipino", "busy_nights": ["Tuesday", "Thursday"], "max_weeknight_mins": 35,
                                         "notes": "Friday is usually homemade pizza."})
        ids = {}
        for t, sv, pr, ck, tags, rating, fav, ings in RECIPES:
            r = c.post("/api/recipes", json={"title": t, "servings": sv, "prep_mins": pr, "cook_mins": ck, "tags": tags, "ingredients": ings,
                                             "instructions": ["Prepare the ingredients.", "Cook as described.", "Serve and enjoy."],
                                             "rating": rating, "favourite": fav}).json()
            ids[t] = r["id"]
        nguyen = c.post("/api/admin/families", json={"name": "Nguyen family"}).json()["id"]
        taylor = [f for f in c.get("/api/admin/overview").json()["families"] if f["name"] == "Taylor family"][0]["id"]
        alex = c.post("/api/admin/users", json={"username": "alex", "display_name": "Alex", "family_id": taylor}).json()
        linh = c.post("/api/admin/users", json={"username": "linh", "display_name": "Linh", "family_id": nguyen}).json()
        n = httpx.Client(base_url=B, timeout=30)
        n.post("/api/auth/login", json={"username": "linh", "code": code(linh["secret"])})
        for t, sv, pr, ck, tags, ings, steps in NGUYEN_RECIPES:
            ids[t] = n.post("/api/recipes", json={"title": t, "servings": sv, "prep_mins": pr, "cook_mins": ck, "tags": tags,
                                                  "ingredients": ings, "instructions": steps}).json()["id"]
        a = httpx.Client(base_url=B, timeout=30)
        a.post("/api/auth/login", json={"username": "alex", "code": code(alex["secret"])})
        # the Taylors' week: today and the next few days
        plan = [(0, "Thai green chicken curry"), (1, "Beef tacos"), (2, None), (6, "Spaghetti bolognese")]  # days 3-5 left for suggestions
        for d, t in plan:
            if t:
                c.post("/api/plan", json={"date": day(d), "recipe_id": ids[t]})
            else:
                c.post("/api/plan", json={"date": day(d), "title": "Leftovers"})
        c.patch(f"/api/recipes/{ids['Beef tacos']}", json={"notes": "Kids like extra cheese. Go easy on the seasoning for Mia."})
        c.put(f"/api/day-notes/{day(1)}", json={"note": "Soccer training 6pm"})
        c.put(f"/api/day-notes/{day(3)}", json={"note": "Office day"})
        c.post("/api/shopping/from-plan", json={"start": day(0), "end": day(1)})
        for item in ["2L milk", "1 loaf sourdough", "6 bananas"]:
            c.post("/api/shopping/item", json={"text": item})

        with sync_playwright() as p:
            browser = p.chromium.launch()

            def phone(user=None, secret=None, w=390, h=844):
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=w < 700, has_touch=w < 700)
                ctx.add_init_script("try{localStorage.setItem('guideSeen','1');localStorage.setItem('planMode','next7')}catch(e){}")
                pg = ctx.new_page()
                if user:
                    pg.request.post(B + "/api/auth/login", data={"username": user, "code": code(secret)})
                return pg

            print("Taking pictures:")
            # signing in and invites (signed out)
            pg = phone()
            pg.goto(B + "/"); pg.wait_for_timeout(700); pg.fill("#username", "alex"); shoot(pg, "sign-in")
            inv = c.post(f"/api/admin/users/{[u for u in c.get('/api/admin/overview').json()['users'] if u['username'] == 'alex'][0]['id']}/reset-authenticator").json()
            pg.goto(inv["invite"]["url"].replace("https://meals.example.com", B)); pg.wait_for_timeout(900); shoot(pg, "invite")
            # Alex signs in properly again with the new secret for the rest
            alex_secret = inv["secret"]

            pg = phone("jamie", en["secret"])
            pg.goto(B + "/#/plan"); pg.wait_for_timeout(900); shoot(pg, "plan")
            pg.locator(f'.daynote[data-note="{day(1)}"]').click(); pg.wait_for_timeout(400); shoot(pg, "day-note")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
            pg.locator(".addbtn").first.click(); pg.wait_for_timeout(700); shoot(pg, "add-meal")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
            pg.locator(".entry", has_text="Leftovers").click(); pg.wait_for_timeout(400); pg.keyboard.press("Escape")
            # suggestions
            pg.click("#suggestWeek"); pg.wait_for_timeout(300); pg.click("#go"); pg.wait_for_timeout(1500)
            rows = pg.locator(".sugg"); rows.nth(1).click(); pg.wait_for_timeout(200)
            pg.locator("#results").scroll_into_view_if_needed(); shoot(pg, "suggestions")
            idea = pg.locator(".sugg", has=pg.locator("[data-find]")).first
            idea.locator("[data-find]").click(); pg.wait_for_timeout(1800)
            idea.locator(".inlinefind").scroll_into_view_if_needed(); shoot(pg, "suggestions-find")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
            # shopping
            pg.click("#weekToList"); pg.wait_for_timeout(700); shoot(pg, "list-picker")
            pg.keyboard.press("Escape")
            pg.goto(B + "/#/shopping"); pg.wait_for_timeout(700); pg.click('#groupSeg [data-g="aisle"]'); pg.wait_for_timeout(300); shoot(pg, "shopping-aisle")
            pg.click('#groupSeg [data-g="meal"]'); pg.wait_for_timeout(300); shoot(pg, "shopping-meal")
            # recipes
            pg.goto(B + "/#/recipes"); pg.wait_for_timeout(800); shoot(pg, "recipes")
            pg.fill("#webQ", "salmon traybake"); pg.click("#webFind button"); pg.wait_for_timeout(1800); shoot(pg, "find-online")
            pg.keyboard.press("Escape")
            # someone else's recipe, as Alex (not an admin)
            pa = phone("alex", alex_secret)
            pa.goto(B + f"/#/recipe/{ids['Beef pho']}"); pa.wait_for_timeout(800)
            pa.evaluate("window.scrollTo(0, 0)"); shoot(pa, "other-familys-recipe")
            pa.goto(B + "/#/shopping"); pa.wait_for_timeout(700)
            pa.click("#userBtn"); pa.click("#reportBtn"); pa.wait_for_timeout(300)
            pa.fill("#fbTitle", "Onions didn't go on the list"); pa.fill("#fbDetails", "I added this week's meals but the onions for the tacos are missing.")
            shoot(pa, "report")
            pa.keyboard.press("Escape")
            pa.goto(B + f"/#/recipe/{ids['Beef tacos']}"); pa.wait_for_timeout(800)
            pa.locator("#notesBtn").scroll_into_view_if_needed(); shoot(pa, "our-notes")
            # settings, account menu, admin
            pg.goto(B + "/#/settings"); pg.wait_for_timeout(700); shoot(pg, "family-settings")
            pg.goto(B + "/#/plan"); pg.wait_for_timeout(600); pg.click("#userBtn"); pg.wait_for_timeout(400); shoot(pg, "account-menu")
            pg.keyboard.press("Escape")
            # the week on a computer
            pd = phone("jamie", en["secret"], 1280, 760)
            pd.add_init_script("try{localStorage.setItem('planMode','week')}catch(e){}")
            pd.goto(B + "/#/plan"); pd.wait_for_timeout(900)
            pd.click('#modeSeg [data-mode="week"]'); pd.wait_for_timeout(600); shoot(pd, "plan-computer")
            browser.close()
    finally:
        app.terminate()


if __name__ == "__main__":
    main()
