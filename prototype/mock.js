/* Prototype only: an in-browser stand-in for the server, with sample data.
   Answers the same /api/... calls the real backend does. Nothing is saved. */
(() => {
  const pad = (n) => String(n).padStart(2, "0");
  const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const today = new Date();
  const T = iso(today);
  const day = (n) => { const d = new Date(today); d.setDate(d.getDate() + n); return iso(d); };
  const mon = (() => { const d = new Date(today); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d; })();
  const wk = (n) => { const d = new Date(mon); d.setDate(d.getDate() + n); return iso(d); };
  const now = () => new Date().toISOString();
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  const R = (id, title, servings, prep, cook, tags, rating, fav, ingredients, instructions, extra = {}) => ({
    id, title, servings, prep_mins: prep, cook_mins: cook, total_mins: prep + cook, tags, rating, favourite: fav,
    ingredients, instructions, description: extra.description || null, source_url: extra.source_url || null,
    image_url: null, notes: extra.notes || null, created_at: now(), updated_at: now(), family_id: 1, shared: extra.shared ?? 1,
  });
  const db = {
    prefs: {
      household_size: 4, meals: ["dinner"], week_start: "monday", dietary: "", likes: "tacos, curries, anything with haloumi",
      dislikes: "mushrooms, very spicy food", cuisines: "Italian, Thai, Mexican, Filipino", busy_nights: ["Tuesday", "Thursday"],
      max_weeknight_mins: 35, units: "metric", staples: "salt, pepper, black pepper, olive oil, vegetable oil, water, sugar, plain flour", notes: "Friday is usually homemade pizza.",
    },
    recipes: [
      R(1, "Spaghetti bolognese", 4, 15, 45, ["italian", "beef", "family favourite"], 5, true,
        ["500g beef mince", "1 brown onion, finely diced", "2 garlic cloves, crushed", "1 carrot, grated", "2 x 400g cans diced tomatoes", "2 tbsp tomato paste", "1 cup beef stock", "1 tsp dried oregano", "400g spaghetti", "Parmesan, to serve"],
        ["Brown the mince in a large pan, breaking it up.", "Add onion, garlic and carrot; cook 5 minutes until soft.", "Stir in tomatoes, paste, stock and oregano. Simmer 30 minutes.", "Cook spaghetti, drain, and serve topped with sauce and parmesan."],
        { source_url: "https://www.recipetineats.com/spaghetti-bolognese/", description: "The weeknight classic — rich, simple and freezer friendly." }),
      R(2, "Chicken & veg stir fry", 4, 15, 12, ["asian", "chicken", "quick"], 4, false,
        ["600g chicken thighs, sliced", "1 head broccoli, cut into florets", "1 red capsicum, sliced", "1 carrot, sliced", "3 tbsp soy sauce", "2 tbsp oyster sauce", "1 tbsp honey", "2 garlic cloves", "1 tbsp grated ginger", "2 cups jasmine rice"],
        ["Cook the rice.", "Stir fry chicken in a hot wok until golden; remove.", "Stir fry vegetables 3 minutes, add garlic and ginger.", "Return chicken, add sauces and honey, toss and serve over rice."]),
      R(3, "Beef tacos", 4, 10, 15, ["mexican", "beef", "quick", "kids love it"], 5, true,
        ["500g beef mince", "1 packet taco seasoning", "8 taco shells", "1 iceberg lettuce, shredded", "2 tomatoes, diced", "1 cup grated cheddar", "1/2 cup sour cream", "1 avocado"],
        ["Brown mince, add seasoning and 1/2 cup water; simmer 5 minutes.", "Warm the shells.", "Set everything out and let everyone build their own."]),
      R(4, "Chicken adobo", 4, 10, 40, ["filipino", "chicken"], 5, true,
        ["1kg chicken thighs, bone in", "1/2 cup soy sauce", "1/3 cup white vinegar", "6 garlic cloves, crushed", "3 bay leaves", "1 tsp black peppercorns", "1 tbsp brown sugar", "2 cups jasmine rice"],
        ["Combine everything except rice in a pot and marinate 20 minutes if you have time.", "Bring to a boil, then simmer covered 25 minutes.", "Uncover and reduce until glossy. Serve with rice."], { shared: 0, notes: "Lola's recipe." }),
      R(5, "Haloumi & roast veg traybake", 4, 15, 35, ["vegetarian", "traybake"], 4, false,
        ["250g haloumi, sliced", "1 sweet potato, cubed", "1 red onion, cut into wedges", "1 zucchini, chopped", "1 red capsicum, chopped", "400g can chickpeas, drained", "2 tbsp olive oil", "1 tsp smoked paprika", "1 lemon", "Baby spinach, to serve"],
        ["Heat oven to 220°C.", "Toss veg and chickpeas with oil and paprika; roast 25 minutes.", "Add haloumi and roast 10 more minutes.", "Squeeze over lemon and serve on spinach."]),
      R(6, "Thai green chicken curry", 4, 10, 20, ["thai", "chicken", "curry"], 4, false,
        ["600g chicken thighs, sliced", "2 tbsp green curry paste", "400ml can coconut milk", "1 cup green beans", "1 zucchini, sliced", "1 tbsp fish sauce", "1 tsp brown sugar", "Thai basil, to serve", "2 cups jasmine rice"],
        ["Fry curry paste in a little oil until fragrant.", "Add chicken and cook 3 minutes.", "Pour in coconut milk, simmer 10 minutes with the vegetables.", "Season with fish sauce and sugar. Serve with rice and basil."]),
      R(7, "Homemade pizza", 4, 20, 15, ["italian", "friday", "kids love it"], 5, true,
        ["4 pizza bases", "1/2 cup passata", "2 cups grated mozzarella", "100g sliced ham", "1 cup pineapple pieces", "1 red capsicum, sliced", "Fresh basil"],
        ["Heat oven to 230°C.", "Spread bases with passata and top as you like.", "Bake 12–15 minutes until bubbling."]),
      R(8, "Salmon, greens & rice", 4, 5, 15, ["fish", "quick", "healthy"], 4, false,
        ["4 salmon fillets", "1 bunch broccolini", "2 cups green beans", "2 tbsp soy sauce", "1 tbsp honey", "1 lemon", "2 cups basmati rice"],
        ["Cook rice.", "Pan-fry salmon skin side down 4 minutes, flip for 2.", "Steam greens. Mix soy and honey and spoon over salmon."]),
      R(9, "Sausages, mash & peas", 4, 10, 25, ["comfort", "kids love it"], 3, false,
        ["8 beef sausages", "1kg potatoes, peeled", "50g butter", "1/2 cup milk", "2 cups frozen peas", "Gravy, to serve"],
        ["Boil potatoes 15 minutes, mash with butter and milk.", "Grill or pan-fry sausages 12 minutes.", "Cook peas. Serve with gravy."]),
      R(10, "Lamb kofta with tzatziki", 4, 20, 12, ["greek", "lamb"], null, false,
        ["500g lamb mince", "1 small onion, grated", "2 garlic cloves", "1 tsp ground cumin", "1 tsp ground coriander", "8 pita breads", "1 cup Greek yoghurt", "1 Lebanese cucumber", "2 tomatoes", "1 cos lettuce"],
        ["Mix mince, onion, garlic and spices; shape onto skewers.", "Grill 10–12 minutes, turning.", "Grate cucumber into yoghurt for tzatziki.", "Serve in pita with salad."]),
    ],
    plan: [],
    shop: [],
    nextId: 1000,
    signedIn: true,
    feedback: [
      { id: 501, user_id: 3, user_name: "Linh", family_name: "Nguyen family", kind: "idea", title: "Plan school lunches too", details: "Would love to plan the kids' lunchboxes for the week.", page: "plan", app_version: "1.7.0", device: "Android phone", status: "new", reply: null, created_at: now(), updated_at: now(), has_screenshot: false },
      { id: 502, user_id: 2, user_name: "Samantha", family_name: "Espartero family", kind: "problem", title: "Onions missing from shopping list", details: "I added the week's meals but the onions didn't show up.", page: "shopping", app_version: "1.7.0", device: "Android phone", status: "in_progress", reply: "Onions were on our pantry staples, I've taken them off.", created_at: now(), updated_at: now(), has_screenshot: false },
    ],
    notes: {},
    families: [{ id: 1, name: "Espartero family", created_at: now() }, { id: 2, name: "Nguyen family", created_at: now() }],
    users: [
      { id: 1, username: "carlo", display_name: "Carlo", family_id: 1, is_admin: true, active: true, totp_enrolled: true, last_login: T, locked: false },
      { id: 2, username: "samantha", display_name: "Samantha", family_id: 1, is_admin: false, active: true, totp_enrolled: true, last_login: day(-2), locked: false },
      { id: 3, username: "linh", display_name: "Linh", family_id: 2, is_admin: false, active: true, totp_enrolled: false, last_login: null, locked: false, invite_state: "sent", invite_expires: day(1) },
    ],
  };
  // a sample QR (real app makes a fresh one per user)
  const SAMPLE_QR = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 29 29"><rect width="29" height="29" fill="#fff"/>' +
    [...Array(29 * 29)].map((_, i) => { const x = i % 29, y = Math.floor(i / 29); const finder = (a, b) => x >= a && x < a + 7 && y >= b && y < b + 7;
      const f = finder(1, 1) || finder(21, 1) || finder(1, 21); let on;
      if (f) { const fx = finder(1, 1) ? x - 1 : finder(21, 1) ? x - 21 : x - 1, fy = finder(1, 21) ? y - 21 : y - 1; on = fx === 0 || fx === 6 || fy === 0 || fy === 6 || (fx >= 2 && fx <= 4 && fy >= 2 && fy <= 4); }
      else on = x > 0 && y > 0 && x < 28 && y < 28 && ((x * 7 + y * 13 + x * y) % 5 < 2);
      return on ? `<rect x="${x}" y="${y}" width="1" height="1"/>` : ""; }).join("") + "</svg>";
  const enrol = (u) => ({ username: u.username, display_name: u.display_name, uri: "otpauth://totp/Meal%20Planner:" + u.username, secret: "JBSW Y3DP EHPK 3PXP", qr_svg: SAMPLE_QR, invite: { url: "https://meals.example.com/invite/sample-link-for-" + u.username, expires_at: day(2), hours: 48, public_url_set: true } });
  const meUser = () => { const u = db.users[0]; return { ...u, family_name: db.families.find((f) => f.id === u.family_id)?.name }; };
  const overview = () => ({
    families: db.families.map((f) => ({ ...f, members: db.users.filter((u) => u.family_id === f.id).length, recipes: f.id === 1 ? db.recipes.length : 0, last_planned: f.id === 1 ? day(9) : null })),
    users: db.users.map((u) => ({ ...u, family_name: db.families.find((f) => f.id === u.family_id)?.name })).sort((a, b) => a.display_name.localeCompare(b.display_name)),
  });
  const P = (date, recipe_id, title, status = "planned", rating = null, notes = null) => {
    const r = db.recipes.find((x) => x.id === recipe_id);
    db.plan.push({ id: db.nextId++, date, meal: "dinner", position: 0, recipe_id, title: r ? r.title : title, servings: null, notes, status, rating, created_at: now() });
  };
  // last week
  P(wk(-7), 1, null, "cooked", 5); P(wk(-6), 2, null, "cooked", 4); P(wk(-5), 4, null, "cooked", 5); P(wk(-4), 9, null, "cooked", 3);
  P(wk(-3), 7, null, "cooked", 5); P(wk(-2), null, "Takeaway"); P(wk(-1), 5, null, "cooked", 4);
  // this week
  P(wk(0), 6); P(wk(1), 3); P(wk(2), 8); P(wk(3), null, "Leftovers"); P(wk(4), 7); P(wk(5), null, "Prawn & chorizo paella", "planned", null, "One-pan Spanish rice with prawns, chorizo, capsicum and peas — new idea to try.");
  // next week
  P(wk(7), 1); P(wk(9), 4);
  db.notes[wk(1)] = "Office day"; db.notes[wk(3)] = "Appointment at 5";
  db.plan.forEach((e) => { if (e.date < T && e.status === "planned" && e.recipe_id) e.status = "cooked"; });

  /* ---------- shopping helpers: a small copy of the server's parser */
  const UNITS = { g: "g", gram: "g", grams: "g", kg: "kg", ml: "ml", l: "l", litre: "l", litres: "l", tsp: "tsp", teaspoon: "tsp", teaspoons: "tsp", tbsp: "tbsp", tablespoon: "tbsp", tablespoons: "tbsp", cup: "cup", cups: "cup", clove: "clove", cloves: "clove", can: "can", cans: "can", tin: "can", bunch: "bunch", packet: "packet", head: "head" };
  const UF = { "½": "1/2", "¼": "1/4", "¾": "3/4", "⅓": "1/3", "⅔": "2/3" };
  const CATS = [
    ["Fruit & Veg", /onion|garlic|tomato|potato|carrot|capsicum|lettuce|spinach|cucumber|zucchini|broccoli|lemon|lime|avocado|ginger|basil|coriander|parsley|sweet potato|beans|broccolini|pineapple|apple|banana|peas(?!.*frozen)|cos\b/],
    ["Meat & Seafood", /chicken|beef|mince|pork|lamb|bacon|ham|sausage|salmon|prawn|fish|chorizo/],
    ["Dairy & Eggs", /milk|cheese|cheddar|parmesan|mozzarella|haloumi|butter|cream|yoghurt|yogurt|egg/],
    ["Bakery", /bread|pita|wrap|tortilla|taco shell|pizza base|roll/],
    ["Frozen", /frozen/],
    ["Herbs & Spices", /cumin|paprika|oregano|cinnamon|peppercorn|bay lea|seasoning|ground coriander|turmeric/],
    ["Pantry", /rice|pasta|spaghetti|sauce|stock|paste|passata|can|tin|chickpea|coconut|honey|vinegar|sugar|oil|gravy|noodle/],
  ];
  const ORDER = ["Fruit & Veg", "Meat & Seafood", "Dairy & Eggs", "Bakery", "Pantry", "Herbs & Spices", "Frozen", "Drinks", "Household", "Other"];
  const num = (s) => s.trim().split(/\s+/).reduce((t, p) => t + (p.includes("/") ? Number(p.split("/")[0]) / Number(p.split("/")[1]) : Number(p)), 0);
  function parse(line) {
    let l = line.trim();
    for (const [k, v] of Object.entries(UF)) l = l.replace(new RegExp("(\\d)" + k), "$1 " + v).replace(k, v);
    let qty = null, unit = null;
    const m = l.match(/^(\d+\s+\d+\/\d+|\d+\/\d+|\d+(?:\.\d+)?)\s*/);
    let rest = l;
    if (m) {
      qty = num(m[1]); rest = l.slice(m[0].length);
      if (/^x\s/i.test(rest)) { rest = rest.slice(2); unit = "x"; }
      else { const u = rest.match(/^([A-Za-z]+)\.?(?=\s|$)/); if (u && UNITS[u[1].toLowerCase()]) { unit = UNITS[u[1].toLowerCase()]; rest = rest.slice(u[0].length).trim(); } }
    }
    let name = rest.replace(/\(.*?\)/g, "").split(",")[0].replace(/\s+(to taste|to serve)$/i, "").trim() || line;
    if (unit === "kg") { qty *= 1000; unit = "g"; } if (unit === "l") { qty *= 1000; unit = "ml"; }
    const key = name.toLowerCase().replace(/\d+\s*(g|ml)\b/g, "").replace(/\b(finely|diced|sliced|chopped|crushed|grated|fresh|large|small|peeled)\b/g, "").replace(/s\b/g, "").replace(/\s+/g, " ").trim();
    return { qty, unit, name, key };
  }
  const cat = (n) => /sauce|paste|\bcans?\b|stock|coconut/.test(n.toLowerCase()) ? "Pantry" : (CATS.find(([, re]) => re.test(n.toLowerCase())) || ["Other"])[0];
  function fmt(q) {
    if (q == null) return "";
    if (Math.abs(q - Math.round(q)) < .02) return String(Math.round(q));
    const w = Math.floor(q), f = q - w, fr = [[.25, "1/4"], [1 / 3, "1/3"], [.5, "1/2"], [2 / 3, "2/3"], [.75, "3/4"]].find(([v]) => Math.abs(v - f) < .03);
    return fr ? (w ? w + " " : "") + fr[1] : q.toFixed(1);
  }
  function text(i) {
    let q = i.qty, u = i.unit;
    if (u === "g" && q >= 1000) { q /= 1000; u = "kg"; }
    if (u === "ml" && q >= 1000) { q /= 1000; u = "L"; }
    const qs = fmt(q);
    if (u === "x") return `${qs} x ${i.name}`;
    if (["g", "kg", "ml", "L"].includes(u)) return `${qs}${u} ${i.name}`;
    return [qs, u ? u + (q > 1 && ["cup", "can", "clove", "bunch", "packet"].includes(u) ? "s" : "") : "", i.name].filter(Boolean).join(" ");
  }
  const label = (title, d) => { if (!d) return title; const x = new Date(d + "T00:00:00"); return `${title} · ${["Sun","Mon","Tue","Wed","Thu","Fri","Sat"][x.getDay()]} ${x.getDate()} ${["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][x.getMonth()]}`; };
  function addLines(lines, factor, source, skip = true) {
    const staples = db.prefs.staples.split(",").map((s) => parse(s).key).filter(Boolean);
    const res = { added: 0, merged: 0, skipped: [] };
    for (const line of lines) {
      if (!line.trim()) continue;
      const p = parse(line);
      if (skip && (staples.includes(p.key) || /^(salt|pepper|water)/.test(p.key))) { res.skipped.push(p.name); continue; }
      const qty = p.qty == null ? null : p.qty * factor;
      const ex = db.shop.find((i) => !i.checked && i.key === p.key && (i.unit || "") === (p.unit || "") && (i.qty == null) === (qty == null));
      if (ex) { if (qty != null) ex.qty += qty; if (source && !ex.sources.includes(source)) ex.sources.push(source); res.merged++; }
      else { db.shop.push({ id: db.nextId++, name: p.name, key: p.key, qty, unit: p.unit, category: cat(p.name), checked: false, sources: source ? [source] : [] }); res.added++; }
    }
    return res;
  }
  const shopping = () => {
    const items = db.shop.map((i) => ({ ...i, text: text(i) }));
    items.sort((a, b) => (a.checked - b.checked) || (ORDER.indexOf(a.category) - ORDER.indexOf(b.category)) || a.name.localeCompare(b.name));
    return { items, categories: ORDER };
  };
  ["2L milk", "1 loaf sourdough", "6 bananas", "1 dozen eggs"].forEach((l) => addLines([l], 1, null, false));
  addLines(db.recipes[5].ingredients, 1, db.recipes[5].title);
  db.shop.slice(0, 2).forEach((i) => (i.checked = true));

  /* ---------- recipe stats */
  const stats = (r) => {
    const past = db.plan.filter((p) => p.recipe_id === r.id && p.date <= T && p.status !== "skipped").map((p) => p.date).sort();
    const fut = db.plan.filter((p) => p.recipe_id === r.id && p.date > T).map((p) => p.date).sort();
    return { ...r, tags: [...r.tags], ingredients: [...r.ingredients], aisles: r.ingredients.map((l) => (/:\s*$/.test(l.trim()) ? null : cat(parse(l).name))), instructions: [...r.instructions], can_edit: true, added_by_family: "Espartero family", times_cooked: past.length, last_cooked: past.at(-1) || null, next_planned: fut[0] || null };
  };
  const entry = (e) => {
    const r = db.recipes.find((x) => x.id === e.recipe_id);
    return { ...e, image_url: null, total_mins: r?.total_mins || null, recipe_servings: r?.servings || null, tags: r?.tags || null };
  };
  const planRange = (s, e) => db.plan.filter((p) => p.date >= s && p.date <= e).sort((a, b) => a.date.localeCompare(b.date) || a.position - b.position).map(entry);
  const renumber = (date, meal) => db.plan.filter((p) => p.date === date && p.meal === meal).sort((a, b) => a.position - b.position).forEach((p, i) => (p.position = i));
  const nextPos = (date, meal) => db.plan.filter((p) => p.date === date && p.meal === meal).length;
  const saveRecipe = (b, id) => {
    const r = id ? db.recipes.find((x) => x.id === id) : { id: db.nextId++, created_at: now() };
    Object.assign(r, b, { tags: (b.tags || []).map((t) => t.toLowerCase()), favourite: !!b.favourite, updated_at: now() });
    r.family_id = 1;
    r.shared = b.shared == null ? (id ? r.shared : 0) : (b.shared ? 1 : 0);
    if (!id) db.recipes.push(r);
    db.plan.forEach((p) => { if (p.recipe_id === r.id) p.title = r.title; });
    return stats(r);
  };

  /* ---------- fake AI */
  const IDEAS = [
    ["Prawn laksa", "Fragrant coconut curry noodle soup with prawns and tofu puffs."],
    ["Greek lemon chicken traybake", "Chicken thighs, potatoes and olives roasted with lemon and oregano."],
    ["Chickpea and spinach curry", "A quick vegetarian curry with coconut and garam masala."],
    ["Honey soy chicken drumsticks", "Sticky oven-baked drumsticks with rice and steamed greens."],
    ["Pumpkin & ricotta pasta bake", "Creamy roast pumpkin pasta bake with spinach and a crunchy cheesy top."],
    ["Pork & veg san choy bow", "Quick lettuce cups with savoury pork mince, water chestnuts and carrot."],
    ["Chicken souvlaki wraps", "Lemon-oregano chicken in warm pita with tzatziki and salad."],
    ["Filipino beef tapa with garlic rice", "Sweet-savoury cured beef strips with garlic fried rice and a fried egg."],
    ["Fish tacos with slaw", "Crumbed white fish, crunchy cabbage slaw and lime mayo."],
  ];
  function suggest(b) {
    const start = new Date(b.start + "T00:00:00");
    const meals = b.meals || db.prefs.meals;
    const filled = new Set(db.plan.filter((p) => !(b.replace_ids || []).includes(p.id)).map((p) => p.date + "|" + p.meal));
    const only = b.only_slots ? new Set(b.only_slots) : null;
    const avoid = new Set((b.avoid || []).map((t) => t.toLowerCase()));
    const slots = [];
    for (let i = 0; i < (b.days || 7); i++) { const d = new Date(start); d.setDate(d.getDate() + i); for (const m of meals) if (!filled.has(iso(d) + "|" + m) && (!only || only.has(iso(d) + "|" + m))) slots.push({ date: iso(d), meal: m, dow: d.getDay() }); }
    if (!slots.length) return { suggestions: [], summary: "Every slot in that range already has a meal." };
    const lib = db.recipes.map(stats).filter((r) => (!r.last_cooked || r.last_cooked < day(-10)) && !avoid.has(r.title.toLowerCase())).sort((a, b) => (b.rating || 3) - (a.rating || 3));
    const ideas = IDEAS.filter(([t]) => !avoid.has(t.toLowerCase()));
    const used = new Set();
    const out = []; let li = 0, ni = Math.floor(Math.random() * IDEAS.length);
    for (const s of slots) {
      const n = Math.max(1, b.options || 1);
      for (let k = 0; k < n; k++) {
        const useNew = b.mode === "new" || (b.mode !== "library" && (k === n - 1 && n > 1 || (n === 1 && out.length % 3 === 2))) || (!lib.length && b.mode !== "library");
        if (b.mode === "library" && li >= lib.length) continue;
        const busy = ["Tuesday", "Thursday"].includes(["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"][s.dow]);
        if (useNew) { if (!ideas.length || used.size >= ideas.length + lib.length) continue; let pick; do { pick = ideas[ni++ % ideas.length]; } while (used.has(pick[0]) && used.size < ideas.length); if (used.has(pick[0])) continue; used.add(pick[0]); const [t, d] = pick; out.push({ date: s.date, meal: s.meal, recipe_id: null, title: t, description: d, reason: "Something new that fits your favourite flavours" }); }
        else { const r = lib[li++ % lib.length]; out.push({ date: s.date, meal: s.meal, recipe_id: r.id, title: r.title, reason: busy && r.total_mins <= 35 ? `Quick (${r.total_mins} min) for a busy night` : r.rating >= 5 ? `Rated 5 stars and not had since ${r.last_cooked ? "a while" : "ever"}` : "Good variety against the rest of the week" }); }
      }
    }
    const got = new Set(out.map((s) => s.date + "|" + s.meal));
    return { unfilled: slots.filter((s) => !got.has(s.date + "|" + s.meal)).map((s) => s.date + "|" + s.meal), suggestions: out, summary: "Balanced the week across chicken, beef, fish and a vegetarian night, kept Tuesday and Thursday under 35 minutes, and left out mushrooms and very spicy dishes. (Prototype: these are sample suggestions.)" };
  }
  const genRecipe = (title, desc) => ({
    title, description: desc || null, servings: 4, prep_mins: 15, cook_mins: 25, total_mins: 40, tags: ["ai", "new"],
    ingredients: ["600g chicken thighs", "1 brown onion, diced", "2 garlic cloves, crushed", "1 red capsicum, sliced", "2 tbsp soy sauce", "1 tbsp honey", "2 cups jasmine rice", "1 bunch coriander"],
    instructions: ["Prep the vegetables and start the rice.", "Brown the protein in a hot pan.", "Add onion, garlic and capsicum; cook until soft.", "Add the sauce, simmer briefly and serve with rice and herbs."],
    notes: "Prototype: the real app has Claude write the full recipe here.",
  });

  /* ---------- router */
  async function handle(method, path, q, b) {
    const seg = path.split("/").filter(Boolean); // e.g. ["recipes","3"]
    const id = Number(seg[1]);
    if (path === "/status") return { version: "1.10.0 (prototype)", ai: true, model: "claude-sonnet-5-5", today: T, needs_setup: false };
    if (path === "/auth/login") { await wait(500); if (!/^\d{6}$/.test(b.code || "")) throw [401, "That username and code don't match. (Prototype: any 6 digits work.)"]; db.signedIn = true; return { user: meUser() }; }
    if (path === "/auth/logout") { db.signedIn = false; return { ok: true }; }
    if (!db.signedIn) throw [401, "Please sign in."];
    if (path === "/auth/me") return { user: meUser() };
    if (path === "/feedback" && method === "POST") { db.feedback.unshift({ id: db.nextId++, user_id: 1, user_name: "Carlo", family_name: "Espartero family", kind: b.kind, title: b.title, details: b.details, page: b.page, app_version: "1.7.0", device: navigator.userAgent, status: "new", reply: null, created_at: now(), updated_at: now(), has_screenshot: !!b.screenshot, shot: b.screenshot }); return { id: 1 }; }
    if (path === "/feedback/mine") return { items: db.feedback.filter((f) => f.user_id === 1) };
    if (path === "/admin/feedback/count") return { new: db.feedback.filter((f) => f.status === "new").length };
    if (path === "/admin/feedback" && method === "GET") {
      const st = q.get("status") || "open";
      const items = db.feedback.filter((f) => st === "all" || (st === "open" ? ["new", "in_progress"].includes(f.status) : f.status === st));
      const counts = {}; db.feedback.forEach((f) => (counts[f.status] = (counts[f.status] || 0) + 1));
      return { items, counts };
    }
    if (seg[0] === "feedback" && seg[2] === "screenshot") return { screenshot: db.feedback.find((f) => f.id === id)?.shot };
    if (seg[0] === "admin" && seg[1] === "feedback") { const fid = Number(seg[2]); if (method === "DELETE") db.feedback = db.feedback.filter((f) => f.id !== fid); else Object.assign(db.feedback.find((f) => f.id === fid), b); return { ok: true }; }
    if (path === "/admin/overview") return { ...overview(), public_url: "https://meals.example.com" };
    if (path === "/admin/families" && method === "POST") { db.families.push({ id: db.nextId++, name: b.name, created_at: now() }); return {}; }
    if (seg[0] === "admin" && seg[1] === "families") { const fid = Number(seg[2]); if (method === "DELETE") { db.families = db.families.filter((f) => f.id !== fid); db.users.forEach((u) => u.family_id === fid && (u.family_id = null)); } else db.families.find((f) => f.id === fid).name = b.name; return { ok: true }; }
    if (path === "/admin/users" && method === "POST") { const u = { id: db.nextId++, username: b.username.toLowerCase(), display_name: b.display_name, family_id: b.family_id, is_admin: b.is_admin, active: true, totp_enrolled: false, last_login: null, locked: false }; db.users.push(u); return enrol(u); }
    if (seg[0] === "admin" && seg[1] === "users") {
      const uid = Number(seg[2]); const u = db.users.find((x) => x.id === uid);
      if (seg[3] === "reset-authenticator") { u.totp_enrolled = false; return enrol(u); }
      if (method === "DELETE") { db.users = db.users.filter((x) => x.id !== uid); return overview(); }
      if ("display_name" in b) u.display_name = b.display_name; if ("family_id" in b) u.family_id = b.family_id; if ("is_admin" in b) u.is_admin = b.is_admin; if ("active" in b) u.active = b.active; if (b.unlock) u.locked = false;
      return overview();
    }
    if (path === "/preferences") { if (method === "PUT") Object.assign(db.prefs, b); return { ...db.prefs }; }
    if (path === "/tags") { const c = {}; db.recipes.forEach((r) => r.tags.forEach((t) => (c[t] = (c[t] || 0) + 1))); return Object.keys(c).sort((a, b) => c[b] - c[a] || a.localeCompare(b)); }
    if (path === "/recipes" && method === "GET") return db.recipes.map(stats).sort((a, b) => (b.favourite - a.favourite) || a.title.localeCompare(b.title));
    if (path === "/recipes" && method === "POST") return saveRecipe(b);
    if (seg[0] === "recipes" && seg[2] === "copy") { const r = db.recipes.find((x) => x.id === id); return saveRecipe({ ...r, title: r.title + " (our version)", shared: false }); }
    if (path === "/recipes/import") {
      await wait(1200);
      if (b.text) return saveRecipe({ ...genRecipe("Pasted recipe"), tags: ["pasted"], shared: true });
      const found = (db.found || []).find((h) => h.url === b.url);
      if (found) {
        await wait(600);
        const r = saveRecipe({ ...genRecipe(found.title), source_url: found.url, total_mins: found.total_mins, servings: 4, tags: ["found online"], shared: true, ingredients: [...found.ingredients, "1 bunch coriander", "1 lime"], notes: "Prototype: the real app imports the recipe from the page you chose." });
        if (b.plan_entry_id) { const e = db.plan.find((p) => p.id === b.plan_entry_id); e.recipe_id = r.id; e.title = r.title; e.notes = null; }
        return r;
      }
      const ex = db.recipes.find((r) => r.source_url === b.url);
      if (ex) return { ...stats(ex), duplicate: true };
      const host = new URL(b.url).hostname.replace(/^(www|m)\./, "");
      if (/youtube|youtu\.be|tiktok|instagram|facebook|fb\.watch|vimeo/.test(host)) {
        await wait(2500);
        const r = saveRecipe({ ...genRecipe("Garlic butter prawn pasta"), description: "Imported from a video.", source_url: b.url, shared: true, tags: ["pasta", "seafood", "quick"], ingredients: ["400g linguine", "500g green prawns, peeled", "60g butter", "6 garlic cloves, finely chopped", "1/2 tsp chilli flakes", "1/2 cup white wine", "1 lemon, zested and juiced", "1/2 cup parmesan, grated", "Handful parsley, chopped"], instructions: ["Cook the linguine in salted water; keep a cup of pasta water.", "Sizzle butter and garlic, add prawns and cook 2 minutes a side.", "Add wine and chilli, reduce by half.", "Toss through pasta, lemon, parmesan and a splash of pasta water. Finish with parsley."], notes: "Prototype: the real app reads the caption, the transcript and frames from the video." });
        return { ...r, imported_with: "video" };
      }
      const r = saveRecipe({ ...genRecipe("Creamy Tuscan chicken"), description: `Imported from ${host}.`, source_url: b.url, shared: true, tags: ["italian", "chicken"], notes: "Prototype: the real app reads the recipe from the page you link." });
      return { ...r, imported_with: "page data" };
    }
    if (seg[0] === "recipes" && id) {
      const r = db.recipes.find((x) => x.id === id);
      if (!r) throw [404, "Recipe not found"];
      if (method === "GET") return stats(r);
      if (method === "PUT") return saveRecipe(b, id);
      if (method === "PATCH") return saveRecipe({ ...r, ...b }, id);
      if (method === "DELETE") { db.recipes = db.recipes.filter((x) => x.id !== id); db.plan.forEach((p) => p.recipe_id === id && (p.recipe_id = null)); return { ok: true }; }
    }
    if (path === "/plan" && method === "GET") return planRange(q.get("start"), q.get("end"));
    if (path === "/plan" && method === "POST") {
      const r = b.recipe_id && db.recipes.find((x) => x.id === b.recipe_id);
      const e = { id: db.nextId++, date: b.date, meal: b.meal || "dinner", position: nextPos(b.date, b.meal || "dinner"), recipe_id: b.recipe_id || null, title: r ? r.title : b.title, servings: b.servings || null, notes: b.notes || null, status: "planned", rating: null, created_at: now() };
      db.plan.push(e); return entry(e);
    }
    if (path === "/plan/move") {
      const e = db.plan.find((p) => p.id === b.id); const old = [e.date, e.meal];
      const others = db.plan.filter((p) => p.date === b.date && p.meal === b.meal && p.id !== e.id).sort((x, y) => x.position - y.position);
      others.splice(b.index ?? others.length, 0, e); Object.assign(e, { date: b.date, meal: b.meal }); others.forEach((p, i) => (p.position = i)); renumber(...old);
      return entry(e);
    }
    if (path === "/plan/swap") {
      const a = db.plan.find((p) => p.id === b.a), c = db.plan.find((p) => p.id === b.b);
      [a.date, c.date] = [c.date, a.date]; [a.meal, c.meal] = [c.meal, a.meal]; [a.position, c.position] = [c.position, a.position]; return { ok: true };
    }
    if (path === "/plan/swap-days") { const na = db.notes[b.a], nb = db.notes[b.b]; delete db.notes[b.a]; delete db.notes[b.b]; if (na) db.notes[b.b] = na; if (nb) db.notes[b.a] = nb; }
    if (path === "/plan/swap-days") { db.plan.forEach((p) => { if (p.date === b.a) p.date = "__"; }); db.plan.forEach((p) => { if (p.date === b.b) p.date = b.a; }); db.plan.forEach((p) => { if (p.date === "__") p.date = b.b; }); return { ok: true }; }
    if (path === "/plan/copy-week") {
      const f = new Date(b.from_start + "T00:00:00"), t = new Date(b.to_start + "T00:00:00");
      const rows = db.plan.filter((p) => p.date >= b.from_start && p.date <= iso(new Date(f.getTime() + 6 * 864e5)));
      rows.forEach((p) => { const d = new Date(t.getTime() + (new Date(p.date + "T00:00:00") - f)); db.plan.push({ ...p, id: db.nextId++, date: iso(d), status: "planned", rating: null }); });
      return { copied: rows.length };
    }
    if (seg[0] === "plan" && id) {
      const e = db.plan.find((p) => p.id === id);
      if (method === "DELETE") { db.plan = db.plan.filter((p) => p.id !== id); return { ok: true }; }
      if (b.recipe_id) { const r = db.recipes.find((x) => x.id === b.recipe_id); if (r) b.title = r.title; }
      Object.assign(e, b);
      if (b.rating && e.recipe_id) { const r = db.recipes.find((x) => x.id === e.recipe_id); if (r && !r.rating) r.rating = b.rating; }
      return entry(e);
    }
    if (path === "/day-notes" && method === "GET") return Object.fromEntries(Object.entries(db.notes).filter(([d]) => d >= q.get("start") && d <= q.get("end")));
    if (seg[0] === "day-notes") { const d = seg[1]; if ((b.note || "").trim()) db.notes[d] = b.note.trim(); else delete db.notes[d]; return { date: d, note: b.note || "" }; }
    if (path === "/history") return db.plan.filter((p) => p.date <= T).sort((a, b) => b.date.localeCompare(a.date)).slice(0, Number(q.get("limit") || 60));
    if (path === "/ai/suggest") { await wait(1400); return suggest(b); }
    if (path === "/ai/find-recipes") {
      await wait(2200);
      const q = b.query.replace(/\b\w/g, (c) => c.toUpperCase());
      const sites = [["RecipeTin Eats", "recipetineats.com", "Tested family recipe with plenty of reviews"], ["taste.com.au", "taste.com.au", "Simple weeknight version, under 40 minutes"], ["BBC Good Food", "bbcgoodfood.com", "Budget-friendly and easy to double"], ["delicious.com.au", "delicious.com.au", "A little more special, great for the weekend"]];
      db.found = sites.map(([site, host, why], i) => ({
        url: `https://www.${host}/recipes/${b.query.toLowerCase().replace(/[^a-z]+/g, "-")}-${i}`, site, why, readable: true, library_id: null,
        title: [q, `Easy ${q}`, `${q} (one-pan)`, `Slow-cooked ${q}`][i], total_mins: [40, 30, 35, 90][i], servings: 4, ingredient_count: [11, 8, 9, 12][i],
        ingredients: ["600g chicken thighs", "2 garlic cloves, crushed", "2 tbsp soy sauce", "1 tbsp honey", "1 brown onion, sliced", "2 cups jasmine rice"],
      }));
      return { query: b.query, results: db.found };
    }
    if (path === "/ai/generate-recipe") {
      await wait(1500);
      const r = saveRecipe(genRecipe(b.title, b.description));
      if (b.plan_entry_id) { const e = db.plan.find((p) => p.id === b.plan_entry_id); e.recipe_id = r.id; e.title = r.title; }
      return r;
    }
    if (path === "/shopping") return shopping();
    if (path === "/shopping/item") return { ...addLines([b.text], 1, null, false), ...shopping() };
    if (path === "/shopping/from-recipe") {
      const r = db.recipes.find((x) => x.id === b.recipe_id);
      const e = b.plan_entry_id && db.plan.find((p) => p.id === b.plan_entry_id);
      if (e) e.listed_at = now();
      return { ...addLines(b.lines || r.ingredients, b.servings && r.servings ? b.servings / r.servings : 1, label(r.title, e?.date)), ...shopping() };
    }
    if (path === "/shopping/from-plan") {
      const tot = { added: 0, merged: 0, skipped: [], recipes: 0 };
      planRange(b.start, b.end).filter((e) => e.recipe_id && (!b.ids || b.ids.includes(e.id))).forEach((e) => {
        const r = db.recipes.find((x) => x.id === e.recipe_id);
        db.plan.find((p) => p.id === e.id).listed_at = now();
        const res = addLines(r.ingredients, (e.servings || db.prefs.household_size) / (r.servings || 4), label(r.title, e.date));
        tot.added += res.added; tot.merged += res.merged; tot.skipped.push(...res.skipped); tot.recipes++;
      });
      tot.skipped = [...new Set(tot.skipped)];
      return { ...tot, ...shopping() };
    }
    if (path === "/shopping/clear") { db.shop = b.all ? [] : db.shop.filter((i) => !i.checked); return shopping(); }
    if (path === "/shopping/ai-tidy") { await wait(1200); return shopping(); }
    if (seg[0] === "shopping" && id) {
      const i = db.shop.find((x) => x.id === id);
      if (method === "DELETE") db.shop = db.shop.filter((x) => x.id !== id);
      else { if ("text" in b) Object.assign(i, parse(b.text)); if ("checked" in b) i.checked = !!b.checked; if ("category" in b) i.category = b.category; }
      return shopping();
    }
    throw [404, "Not found in prototype"];
  }

  const realFetch = window.fetch.bind(window);
  window.fetch = async (url, opts = {}) => {
    const u = new URL(url, location.href);
    if (!u.pathname.startsWith("/api") && !String(url).startsWith("/api")) return realFetch(url, opts);
    const path = String(url).replace(/^\/api/, "").split("?")[0];
    const q = new URLSearchParams(String(url).split("?")[1] || "");
    const body = typeof opts.body === "string" ? JSON.parse(opts.body) : {};
    await wait(60);
    try {
      const data = await handle(opts.method || "GET", path, q, body);
      return new Response(JSON.stringify(data), { status: 200, headers: { "Content-Type": "application/json" } });
    } catch (e) {
      const [status, detail] = Array.isArray(e) ? e : [500, String(e)];
      if (!Array.isArray(e)) console.error(e);
      return new Response(JSON.stringify({ detail }), { status, headers: { "Content-Type": "application/json" } });
    }
  };
})();
