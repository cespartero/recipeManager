# Meal Planner

A self-hosted family meal planner. Plan the week and move meals around, import recipes from links, build a shopping list in one tap, and get AI meal suggestions from Claude based on your history and preferences.

## Run it

Every push to `main` builds a Docker image with GitHub Actions and publishes it to `ghcr.io/cespartero/recipemanager`. The image is also rebuilt weekly, so video imports keep working as sites change.

On your Docker host:

```bash
git clone https://github.com/cespartero/recipemanager.git
cd recipemanager
cp .env.example .env          # add your Anthropic API key (optional: the app works without AI)
docker compose pull           # fetch the image GitHub built
docker compose up -d
```

The repo is private, so the image is too. Log the Docker host in to GitHub's registry once, with a personal access token (classic) that has the `read:packages` scope:

```bash
echo <token> | docker login ghcr.io -u cespartero --password-stdin
```

To update later: `git pull && docker compose pull && docker compose up -d`.

To build on the host instead of pulling, run `docker compose up -d --build`. That needs no registry login.

Open http://<your-docker-host>:8085. Data lives in `./data/mealplanner.db` (SQLite). Back up that folder, or use **Settings → Download backup**. If port 8085 is taken, change it in `docker-compose.yml`.

## AI features (Claude API)

Set `ANTHROPIC_API_KEY` in `.env` and restart (`docker compose up -d`). Without a key the AI buttons are hidden and everything else still works.

- **Suggest meals** fills the empty slots for a week, a day or a single meal. It uses your preferences, your ratings and the last ~80 meals. Choose "My recipes only", "New ideas" or a mix.
- **Write the full recipe** turns a new-idea suggestion into a saved recipe.
- **AI import** handles pages with no standard recipe data, recipe text you paste in, and video links (below).
- **Tidy up** merges duplicates on the shopping list and sorts it into supermarket sections.

You get the API key from https://console.anthropic.com. It's billed per use, separately from a Claude Pro/Max plan. A week of suggestions costs a few cents. For cheaper calls, set `ANTHROPIC_MODEL=claude-haiku-5-5`.

## Importing from a video link

Paste (or share from your phone) a link from YouTube, TikTok, Instagram, Facebook, Vimeo, Pinterest or Reddit. Claude can't watch video or hear audio, so the app gathers what Claude can read and sends it in one API call:

1. **The caption or description.** If it links to a written recipe page with proper recipe data, that recipe is imported directly (no AI needed).
2. **What's said.** The app uses the video's captions. When a video has none, it transcribes the audio inside the container with [faster-whisper](https://github.com/SYSTRAN/faster-whisper). The speech model (~150 MB) downloads into `./data/models` the first time. Set `TRANSCRIBE=off` to skip this.
3. **What's shown.** Eight frames from through the video are included, so ingredient lists and quantities shown on screen are picked up.

A typical short video takes 20–60 seconds to import. The recipe keeps a link back to the video.

- **Instagram and Facebook** often refuse to share videos without a login. If those links fail, export your browser's cookies for those sites to `./data/cookies.txt` in Netscape format (for example with a "Get cookies.txt" browser extension). Treat that file like a password.
- **When a site changes and imports start failing**, run the "Build Docker image" workflow from the repo's Actions tab (or wait for the weekly rebuild), then `docker compose pull && docker compose up -d` to pick up the latest yt-dlp.

## Using it

- **Plan**: switch between **Week** (Mon–Sun), **Next 7 days** (from today) and **Month**. Drag a meal to another day to move it, or onto another meal to swap them; on a phone, press and hold first. Tap a meal to move it, swap it, change it, rate it, or mark it cooked or skipped. In the month view on a phone, tap a day to see and change its meals. The ⋯ menu on a day swaps whole days, and the ⋯ menu at the top copies the previous 7 days.
- **Recipes**: paste a link to a recipe page or a video and press Import. Most recipe sites (RecipeTin Eats, taste.com.au, BBC Good Food and so on) import straight from the recipe data in the page.
- **Shopping**: tap the cart on the week, a day, a meal or a recipe. Ingredients are scaled to servings and merged ("1 onion" + "1 onion" becomes "2 onion"). They're grouped by aisle, and pantry staples (set in Settings) are skipped. The list refreshes every 15 seconds, so two phones can shop together.
- **Settings**: household size, which meals to plan, likes, dislikes and busy nights. These shape the AI suggestions.

## Install on Android and share links straight in

Put the app behind HTTPS (for example `meals.yourdomain` on your reverse proxy). Open it in Chrome and choose **Add to Home screen**. It installs like an app and shows up in Android's **Share** menu, so sharing a recipe page from Chrome, or a video from the YouTube, TikTok or Instagram app, imports it. Installing and sharing need HTTPS; over plain http the app still works as a normal web page.

There's no login, so keep the app on your home network or put it behind your proxy's auth.

## Development

```bash
pip install -r requirements.txt
DB_PATH=./data/dev.db uvicorn app.main:app --reload
```

- `app/main.py`: the API (FastAPI)
- `app/ingredients.py`: ingredient parsing, scaling, merging and aisle categories
- `app/importer.py`: recipe import from web pages (schema.org data via recipe-scrapers, with Claude as a fallback)
- `app/video.py`: recipe import from video links (yt-dlp, captions or faster-whisper, ffmpeg frames, Claude)
- `app/ai.py`: Claude calls (structured output through tool use)
- `app/static/`: the front end (plain HTML/CSS/JS, no build step)
- `prototype/`: the front end with sample data, used for design reviews. Run `python3 prototype/build.py` to build `prototype/index.html`.
- `.github/workflows/docker.yml`: builds and publishes the Docker image
