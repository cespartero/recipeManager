"""Import a recipe from a link to a cooking video (YouTube, TikTok, Instagram, Facebook, ...).

Claude can't watch video or hear audio, so this gathers what it can read and sends that in one API call:
  1. the post's title and caption/description, and any recipe page it links to (imported directly if it has recipe data)
  2. the spoken words: the platform's captions, or a local transcript (faster-whisper) when there are none
  3. a handful of frames from the video, so on-screen ingredient lists and quantities are seen too
"""
import base64
import glob
import os
import re
import subprocess
import tempfile
import logging
import threading

import httpx

from . import ai
from .importer import ImportError_, fetch, from_structured

VIDEO_HOSTS = re.compile(
    r"(^|\.)(youtube\.com|youtu\.be|tiktok\.com|instagram\.com|facebook\.com|fb\.watch|vimeo\.com|"
    r"x\.com|twitter\.com|v\.redd\.it|reddit\.com|pinterest\.[a-z.]+|pin\.it|threads\.net)$", re.I)
SKIP_LINK_HOSTS = re.compile(
    r"(youtube|youtu\.be|tiktok|instagram|facebook|fb\.|twitter|x\.com|pinterest|amazon|amzn|linktr\.ee|patreon|"
    r"spotify|apple\.com|bit\.ly/.*shop|shopmy|ltk|liketoknow|threads\.net)", re.I)

TRANSCRIBE = os.environ.get("TRANSCRIBE", "on").lower() not in ("0", "off", "false", "no")
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base")
MAX_DOWNLOAD_MINUTES = int(os.environ.get("VIDEO_MAX_MINUTES", "30"))
FRAMES = int(os.environ.get("VIDEO_FRAMES", "8"))
COOKIES = os.environ.get("YTDLP_COOKIES")  # optional cookies.txt, helps with Instagram/Facebook

log = logging.getLogger("mealplanner.video")
_whisper = None
_whisper_lock = threading.Lock()


def is_video_url(url: str) -> bool:
    host = httpx.URL(url).host or ""
    return bool(VIDEO_HOSTS.search(host))


def _ydl_opts(extra: dict | None = None) -> dict:
    o = {"quiet": True, "no_warnings": True, "noplaylist": True, "socket_timeout": 20}
    if COOKIES and os.path.exists(COOKIES):
        o["cookiefile"] = COOKIES
    o.update(extra or {})
    return o


def _info(url: str) -> dict:
    from yt_dlp import YoutubeDL
    try:
        with YoutubeDL(_ydl_opts({"skip_download": True})) as y:
            return y.extract_info(url, download=False)
    except Exception as e:  # yt-dlp raises many types
        msg = re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*[^:]+:\s*)?", "", str(e).split("\n")[0])[:200]
        hint = " Instagram and Facebook often need a cookies file (see README)." if re.search(r"instagram|facebook", url, re.I) else ""
        raise ImportError_(f"Couldn't read that video: {msg}.{hint}") from e


def _vtt_to_text(vtt: str) -> str:
    out, last = [], None
    for line in vtt.splitlines():
        line = line.strip()
        if not line or "-->" in line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or line.isdigit():
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()
        if line and line != last:  # auto-captions repeat each line as it scrolls
            out.append(line)
            last = line
    return " ".join(out)


def _captions(info: dict) -> str:
    for key in ("subtitles", "automatic_captions"):
        tracks = info.get(key) or {}
        langs = [l for l in tracks if l == "en" or l.startswith("en")] or [l for l in tracks if "orig" in l] or list(tracks)[:1]
        for lang in langs:
            for t in tracks[lang]:
                if t.get("ext") == "vtt" and t.get("url"):
                    try:
                        r = httpx.get(t["url"], timeout=20, follow_redirects=True)
                        if r.status_code == 200:
                            text = _vtt_to_text(r.text)
                            if len(text) > 40:
                                return text
                    except httpx.HTTPError:
                        pass
    return ""


def _download(url: str, folder: str) -> str | None:
    from yt_dlp import YoutubeDL
    opts = _ydl_opts({
        "format": "worst[height>=360][ext=mp4]/worst[height>=240]/best[height<=480]/worst",
        "outtmpl": os.path.join(folder, "video.%(ext)s"),
        "max_filesize": 300 * 1024 * 1024,
    })
    try:
        with YoutubeDL(opts) as y:
            y.download([url])
    except Exception:
        return None
    files = glob.glob(os.path.join(folder, "video.*"))
    return files[0] if files else None


def _duration(path: str) -> float:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return float(out)
    except (ValueError, subprocess.SubprocessError):
        return 0.0


def _frames(path: str, folder: str, n: int = FRAMES) -> list[str]:
    """n evenly spaced JPEG frames, base64-encoded, skipping the very start and end."""
    dur = _duration(path)
    if dur <= 0 or n <= 0:
        return []
    out = []
    for i in range(n):
        t = dur * (i + 0.5) / n
        f = os.path.join(folder, f"f{i}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                        "-vf", "scale='min(768,iw)':-2", "-q:v", "5", f], timeout=60)
        if os.path.exists(f):
            with open(f, "rb") as fh:
                out.append(base64.b64encode(fh.read()).decode())
    return out


def _transcribe(path: str) -> str:
    global _whisper
    if not TRANSCRIBE:
        return ""
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return ""
    try:
        with _whisper_lock:
            if _whisper is None:
                _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8",
                                        download_root=os.environ.get("WHISPER_DIR", "/data/models"))
            segments, _ = _whisper.transcribe(path, vad_filter=True)
            return " ".join(s.text.strip() for s in segments)
    except Exception as e:  # no model download, odd audio, etc.: carry on with captions and frames
        log.warning("Transcription failed: %s", e)
        return ""


def _keep_image(url: str | None) -> str | None:
    """Social thumbnails are signed links that expire, so store a small copy in the recipe."""
    if not url:
        return None
    try:
        r = httpx.get(url, timeout=15, follow_redirects=True)
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and len(r.content) < 600_000:
            return f"data:{r.headers['content-type'].split(';')[0]};base64,{base64.b64encode(r.content).decode()}"
    except httpx.HTTPError:
        pass
    return url


def _linked_recipe(description: str) -> tuple[dict | None, str | None]:
    """Many creators link the written recipe in the description: use it when it has proper recipe data."""
    for link in re.findall(r"https?://[^\s)\]>\"']+", description or "")[:8]:
        link = link.rstrip(".,!")
        if SKIP_LINK_HOSTS.search(link):
            continue
        try:
            data = from_structured(fetch(link), link)
        except Exception:
            continue
        if data and len(data.get("ingredients", [])) >= 3:
            return data, link
    return None, None


def _from_material(title: str, description: str, transcript: str, frames: list[str], url: str | None) -> dict:
    if not ai.configured():
        raise ImportError_("Importing from video needs the AI key (ANTHROPIC_API_KEY).")
    if not (description.strip() or transcript.strip() or frames):
        raise ImportError_("Couldn't get anything to read from that video.")
    data = ai.extract_recipe_from_video(title, description, transcript, frames, url)
    if data.get("title") == "NO_RECIPE" or not data.get("ingredients"):
        raise ImportError_("Couldn't find a recipe in that video.")
    data["total_mins"] = (data.get("prep_mins") or 0) + (data.get("cook_mins") or 0) or None
    return data


def import_video_url(url: str) -> dict:
    info = _info(url)
    title = info.get("title") or ""
    description = info.get("description") or ""
    thumb = info.get("thumbnail")
    page = info.get("webpage_url") or url

    linked, link = _linked_recipe(description)
    if linked:
        linked["source_url"] = url
        linked["image_url"] = linked.get("image_url") or _keep_image(thumb)
        linked["notes"] = f"From the video: {page}\nWritten recipe: {link}"
        linked["imported_with"] = "the recipe page linked from the video"
        return linked

    transcript = _captions(info)
    frames: list[str] = []
    duration = info.get("duration") or 0
    if duration and duration > MAX_DOWNLOAD_MINUTES * 60:
        how = "captions"  # too long to download: go on the text alone
    else:
        with tempfile.TemporaryDirectory() as tmp:
            path = _download(url, tmp)
            if path:
                frames = _frames(path, tmp)
                if not transcript:
                    transcript = _transcribe(path)
        how = "video"
    data = _from_material(title, description, transcript, frames, page)
    data["source_url"] = url
    data["image_url"] = _keep_image(thumb)
    data["imported_with"] = how
    return data
