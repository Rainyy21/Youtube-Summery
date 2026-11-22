import json
from pathlib import Path

CACHE_DIR = Path("~/.cache/yt-summarizer").expanduser()
LAST_FILE = "last_url.txt"


def write_cache(name, text):
    """Write a file in the cache. Only warns on failure, the cache is optional."""
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        # write next to it, then swap, so Ctrl-C can't leave half a file
        temp = CACHE_DIR / f"{name}.tmp"
        temp.write_text(text, encoding="utf-8")
        temp.replace(CACHE_DIR / name)
    except OSError as e:
        print(f"Couldn't write to the cache ({e}), carrying on without it.")


def save(video_id, title, duration, channel, transcript):
    """Remember a video's details and transcript."""
    video = {
        "title": title,
        "duration": duration,
        "channel": channel,
        "transcript": transcript,
    }
    write_cache(f"{video_id}.json", json.dumps(video))


def load(video_id):
    """Return the saved video, or {} if there isn't a usable one."""
    try:
        video = json.loads((CACHE_DIR / f"{video_id}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(video, dict) or not video.get("transcript"):
        return {}
    return video


def save_last(url):
    """Remember the link, so --retry works without one."""
    write_cache(LAST_FILE, url)


def load_last():
    """Return the last link used, or None."""
    try:
        return (CACHE_DIR / LAST_FILE).read_text(encoding="utf-8").strip() or None
    except (OSError, ValueError):
        return None
