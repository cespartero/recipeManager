# Meal Planner

A self-hosted meal planner for several families. Plan the week and move meals around, import recipes from websites and videos, build a shopping list in one tap, and get AI meal suggestions from Claude based on your history and preferences.

## User guide

Everyday users have a guide inside the app: **your name → How to use Meal Planner**, or the link on the sign-in screen. It has pictures and a search box, and new users are offered it after their first sign-in. The source is [`app/static/guide.md`](app/static/guide.md), and its pictures are in `app/static/guide/`.

The pictures are real screenshots taken from a made-up household. After changing how the app looks, retake them with `python3 tools/guide_screenshots.py` (needs Playwright). The script runs the app on a throwaway database, with a stand-in AI, and never touches real data.

## Families, users and sign-in

- **Families** each have their own meal plan, shopping list, preferences, ratings, favourites and recipe notes.
- **The recipe library is shared** by every family. Only the family that added a recipe (or the app admin) can edit or delete it; anyone else can save a copy to change.
- **Users** belong to one family. They sign in with a username and a 6-digit code from Microsoft Authenticator or Google Authenticator. There are no passwords. A sign-in lasts 90 days on each device.
- **The app admin** creates families and users, and can move users between families, reset a lost authenticator, unlock an account after too many wrong codes, disable sign-in, or delete a user. There is no public sign-up.

Codes can only be used once, and 5 wrong codes lock the account for 10 minutes. Put the app behind HTTPS (your reverse proxy) before you use it outside your home network.

## Run it in Portainer

Every push to `main` builds a Docker image with GitHub Actions and publishes it to `ghcr.io/cespartero/recipemanager`. The image is also rebuilt weekly, so video imports keep working as sites change. Portainer deploys the stack straight from this repo and pulls that image.

**1. Let Portainer pull the private image (once).** Create a GitHub personal access token (classic) with the `repo` and `read:packages` scopes. In Portainer, go to **Registries → Add registry → Custom registry**:
- Name: `ghcr`
- Registry URL: `ghcr.io`
- Authentication: on, username `cespartero`, password = the token

**2. Create the stack.** Go to **Stacks → Add stack**, name it `mealplanner`, and choose **Repository**:
- Repository URL: `https://github.com/cespartero/recipeManager`
- Repository reference: `refs/heads/main`
- Compose path: `docker-compose.yml`
- Authentication: on, username `cespartero`, personal access token = the same token
- **Environment variables**: add `ANTHROPIC_API_KEY` = your key. Optional: `PORT` (default 8085), `ANTHROPIC_MODEL`, `TRANSCRIBE=off`, `WHISPER_MODEL`.

Click **Deploy the stack**, then open `http://<docker-host>:8085`.

**First run: create the admin.** The app asks for a one-time setup code. Find it in Portainer under **Containers → mealplanner → Logs**, in a box headed "FIRST-TIME SETUP". Enter it with your name, a username and your family's name, then scan the QR code with your authenticator app and enter the code it shows. Until this is done nobody can use the app, and the setup code changes each time the container restarts.

**Set `PUBLIC_URL`** on the stack to the address people use to reach the app, for example `https://meals.yourdomain`. Invite links use it. Without it they use whatever address you're on, which won't work from outside your home if that's a local IP.

**Add people.** Go to **Admin → New user** and choose their family. Then either:
- **Send an invite link** (the default). Share or copy the message to them by text or WhatsApp. They open it on their phone and tap **Add to my authenticator app**, which opens Microsoft or Google Authenticator with Meal Planner filled in. They enter the code it shows and they're signed in. The link works once and expires after 48 hours (`INVITE_HOURS`). A new link cancels the old one.
- **Set up now, in person**: they scan the QR code on your screen.

If someone loses their phone or the link expires, use **Manage → New invite link** (or **Reset authenticator** for someone already set up), which also signs them out everywhere.

**3. Updates.** Choose one:
- **Automatic (recommended).** In the stack, turn on **GitOps updates → Webhook**, tick **Re-pull image**, and copy the webhook URL. In GitHub, go to the repo's **Settings → Secrets and variables → Actions → New repository secret**, name it `PORTAINER_WEBHOOK` and paste the URL. After each build, GitHub calls the webhook and Portainer redeploys with the new image. Portainer must be reachable from the internet for this (for example through your reverse proxy).
- **Manual.** In the stack, click **Pull and redeploy** with **Re-pull image** ticked.

Don't use the polling option: it can redeploy before GitHub has finished building the new image.

**Your data** is in the `mealplanner_mealplanner-data` Docker volume, and it survives redeploys. Back it up with your usual volume backups, or use **Family settings → Download backup** in the app (the admin's download includes every family). To keep the data in a host folder instead, see the comment in `docker-compose.yml`.

### Without Portainer

```bash
git clone https://github.com/cespartero/recipeManager.git && cd recipeManager
cp .env.example .env                 # add your ANTHROPIC_API_KEY
echo <token> | docker login ghcr.io -u cespartero --password-stdin
docker compose pull && docker compose up -d
```

To build on the host instead of pulling: `docker compose -f docker-compose.yml -f docker-compose.build.yml up -d --build`.

## AI features (Claude API)

Set `ANTHROPIC_API_KEY` in `.env` and restart (`docker compose up -d`). Without a key the AI buttons are hidden and everything else still works.

- **Suggest meals** fills the empty slots from today onwards (a week, a day or a single meal), using your preferences, ratings, recent meals and day notes. "My recipes only" only ever suggests library recipes; "New ideas" never suggests anything already in your library or eaten recently; nothing repeats within a set. Untick the ones you don't want and **Replace unticked** asks again for just those, never repeating anything already shown. **Find recipes online** on a new idea shows real recipes right there; pick one and it's planned with that recipe.
- **Find recipes online** searches recipe sites for a new-idea suggestion (or anything you type on the Recipes page) using Claude's web search. You see a few real recipes with photo, time and ingredients, then add the one you like to the library, straight into that day's plan if you came from the plan. If none suit, AI can write one instead. Web search costs about US$0.01 per search on top of normal usage, a few cents per idea; it's on by default for Anthropic API organisations (Console → Settings → Privacy if it's been turned off).
- **AI import** handles pages with no standard recipe data, recipe text you paste in, and video links (below).
- **Tidy up** merges duplicates on the shopping list and sorts it into supermarket sections.

**Prompt caching** is on for the calls that repeat: meal suggestions (your family's preferences, library and history are sent first and reused by "Replace unticked" and the app's own follow-up calls) and online recipe search. One-off calls such as imports aren't cached, because writing to the cache costs a little more than a normal request. Each AI call writes a line to the container log with its cache use (`cache_write` / `cache_read`), so you can see the savings in Portainer's logs. Set `PROMPT_CACHE=off` to turn caching off.

You get the API key from https://console.anthropic.com. It's billed per use, separately from a Claude Pro/Max plan. A week of suggestions costs a few cents. For cheaper calls, set `ANTHROPIC_MODEL=claude-haiku-5-5`.

## Importing from a video link

Paste (or share from your phone) a link from YouTube, TikTok, Instagram, Facebook, Vimeo, Pinterest or Reddit. Claude can't watch video or hear audio, so the app gathers what Claude can read and sends it in one API call:

1. **The caption or description.** If it links to a written recipe page with proper recipe data, that recipe is imported directly (no AI needed).
2. **What's said.** The app uses the video's captions. When a video has none, it transcribes the audio inside the container with [faster-whisper](https://github.com/SYSTRAN/faster-whisper). The speech model (~150 MB) downloads into the data volume the first time. Set `TRANSCRIBE=off` to skip this.
3. **What's shown.** Eight frames from through the video are included, so ingredient lists and quantities shown on screen are picked up.

A typical short video takes 20–60 seconds to import. The recipe keeps a link back to the video.

- **Instagram and Facebook** often refuse to share videos without a login. If those links fail, export your browser's cookies for those sites in Netscape format and put the file at `/data/cookies.txt` inside the container (for example `docker cp cookies.txt mealplanner:/data/cookies.txt`) (for example with a "Get cookies.txt" browser extension). Treat that file like a password.
- **When a site changes and imports start failing**, run the "Build Docker image" workflow from the repo's Actions tab (or wait for the weekly rebuild), then redeploy (automatic if you set up the webhook) to pick up the latest yt-dlp.

## Connect an AI tool (MCP)

The app is an [MCP](https://modelcontextprotocol.io) server, so AI tools such as n8n, Home Assistant, ChatGPT, Claude Desktop, Cursor and VS Code can use it.

- **URL:** `https://<your PUBLIC_URL>/mcp`
- **Transport:** Streamable HTTP (plain JSON responses, no sessions). Protocol versions 2024-11-05 to 2025-11-25; newer clients fall back automatically.
- **Authentication:** a personal access token, sent as `Authorization: Bearer mpat_…` (or `X-API-Key: mpat_…`).

To get a token: your name (top right) → **AI access (MCP)** → **New token**. The token is shown once; make one per tool so you can revoke them separately. A token acts as you: the AI sees and changes your family's plan, shopping list and preferences, plus the shared recipe library. It can't manage users or see other families. Like in the app, it can edit or delete only recipes its family added (the app admin's token can edit any), but it can set its family's own rating, favourite and notes on any recipe. Disabling or deleting a user, or revoking the token, cuts it off immediately.

Tools: `get_today`, `get_meal_plan`, `set_day_note`, `add_meal`, `update_meal`, `move_meal`, `swap_meals`, `remove_meal`, `search_recipes`, `get_recipe`, `create_recipe`, `update_recipe`, `delete_recipe`, `import_recipe`, `find_recipes_online`, `suggest_meals`, `get_shopping_list`, `add_to_shopping_list`, `add_recipe_to_shopping_list`, `add_plan_to_shopping_list`, `check_shopping_item`, `remove_shopping_item`, `clear_checked_items`, `get_preferences`, `update_preferences`, `get_meal_history`.

`suggest_meals`, `find_recipes_online` and AI imports use your Anthropic key, so they count towards your Anthropic usage.

**n8n:** add an **MCP Client Tool** to an AI Agent node. Endpoint: the URL above; Server Transport: **HTTP Streamable**; Authentication: **Bearer Auth** with the token.

**Clients configured with JSON:**

```json
{
  "mcpServers": {
    "meal-planner": {
      "type": "http",
      "url": "https://meals.yourdomain/mcp",
      "headers": { "Authorization": "Bearer mpat_..." }
    }
  }
}
```

Your reverse proxy needs to pass the `Authorization` header through (most do by default). Requests from web pages on other sites are refused.

## Using it

- **Plan**: switch between **Week** (Mon–Sun), **Next 7 days** (from today) and **Month**. Add a note to a day ("Office day", "Appointment at 5") from its ⋯ menu; suggestions take it into account. Drag a meal to another day to move it, or onto another meal to swap them; on a phone, press and hold first. Tap a meal to move it, swap it, change it, rate it, or mark it cooked or skipped. In the month view on a phone, tap a day to see and change its meals. The ⋯ menu on a day swaps whole days, and the ⋯ menu at the top copies the previous 7 days.
- **Recipes**: paste a link to a recipe page or a video and press Import. Most recipe sites (RecipeTin Eats, taste.com.au, BBC Good Food and so on) import straight from the recipe data in the page. Imported recipes join the shared library; recipes a family types in (and copies it makes) start **family only**, hidden from other families, and each recipe has a switch to change that.
- **Shopping**: tap the cart on the plan to choose which meals you're shopping for (meals already added to a list are marked and unticked, so separate shops stay separate), or add a single meal or recipe. Group the list **by aisle** or **by meal** (each planned meal with its day, with "Tick all"; an ingredient shared by two meals shows under both). Ingredients are scaled to servings and merged ("1 onion" + "1 onion" becomes "2 onion"). Every ingredient is sorted into its supermarket aisle by Claude the first time it's seen (one batched call per recipe, remembered after that, so each ingredient is only asked about once; existing recipes are sorted in the background at start-up). Moving an item to another aisle on the list is remembered for everyone. Without an API key, a built-in keyword guess is used. Pantry staples (set in Settings) are skipped. The list refreshes every 15 seconds, so two phones can shop together.
- **Family settings**: household size, metric or imperial units, which meals to plan, likes, dislikes and busy nights. These shape the AI suggestions and are shared by everyone in the family.
- **Admin** (app admin only): families and users, and an **Inbox** of problems, ideas and questions people send with **Report a problem or idea** (from their account menu or the Help page). Each report includes the screen they were on, the app version, their device and an optional screenshot. Set a status (New, In progress, Done, Won't do) and reply; they see your reply in the same form. The Admin tab shows how many reports are new.

## Install on Android and share links straight in

Put the app behind HTTPS (for example `meals.yourdomain` on your reverse proxy). Open it in Chrome and choose **Add to Home screen**. It installs like an app and shows up in Android's **Share** menu, so sharing a recipe page from Chrome, or a video from the YouTube, TikTok or Instagram app, imports it. Installing and sharing need HTTPS; over plain http the app still works as a normal web page.

If you share a link to the app before signing in, it imports once you've signed in.

## Development

```bash
pip install -r requirements.txt
DB_PATH=./data/dev.db uvicorn app.main:app --reload
```

- `app/main.py`: the API (FastAPI); every plan, list and preference query is scoped to the signed-in user's family
- `app/auth.py`: authenticator sign-in (TOTP), sessions, lockout, invite links, personal access tokens and first-run setup
- `app/mcp_server.py`: the MCP server (JSON-RPC over Streamable HTTP) and its tools
- `app/ingredients.py`: ingredient parsing, scaling, merging and aisle categories
- `app/importer.py`: recipe import from web pages (schema.org data via recipe-scrapers, with Claude as a fallback)
- `app/video.py`: recipe import from video links (yt-dlp, captions or faster-whisper, ffmpeg frames, Claude)
- `app/ai.py`: Claude calls (structured output through tool use)
- `app/static/`: the front end (plain HTML/CSS/JS, no build step)
- `tools/guide_screenshots.py`: retakes the user guide's pictures
- `prototype/`: the front end with sample data, used for design reviews. Run `python3 prototype/build.py` to build `prototype/index.html`.
- `.github/workflows/docker.yml`: builds and publishes the Docker image

## Releasing an update

1. Bump `VERSION` in `app/main.py`.
2. Add the new version **at the top** of `app/static/whatsnew.md` (a `## 1.x.y: Title` heading and a few plain-English bullets for users). The app's **What's new** page (linked in the footer) shows the latest 5 versions; older ones move to its **Older versions** page by themselves.
3. Commit and push; GitHub Actions builds the image.
