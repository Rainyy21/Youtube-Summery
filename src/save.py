import json
from pathlib import Path
from datetime import date
from config import get_output_dir
from transcript import stamp

# filenames max out at 255 bytes; leaves room for " (transcript) (2).md"
MAX_NAME_BYTES = 200


def write_note(folder, filename, content):
    """Create the folder if needed, pick a free path, write the file."""
    folder.mkdir(parents=True, exist_ok=True)
    path = unique_path(folder, filename)
    path.write_text(content, encoding="utf-8")
    return path


def clean_filename(title, max_length=100):
    """Remove characters that break filenames, cap the length in characters
    and in bytes, and never return an empty string."""
    chars_to_remove = r'\/:*?"<>|'
    clean_text = title.translate(str.maketrans("\n\t", "  ", chars_to_remove))
    clean_text = clean_text.strip(" .")
    clean_text = clean_text[:max_length]
    # one character can be 4 bytes; "ignore" drops one that got cut in half
    clean_text = clean_text.encode("utf-8")[:MAX_NAME_BYTES].decode("utf-8", "ignore")
    clean_text = clean_text.rstrip(" .")
    return clean_text or "untitled"


def unique_path(folder, name):
    """Return folder/name.md, or name (2).md, (3)... if it already exists."""
    path = folder / f"{name}.md"
    counter = 2
    while path.exists():
        path = folder / f"{name} ({counter}).md"
        counter += 1
    return path


def video_properties(video_id=None, channel=None, duration=None):
    """Return frontmatter lines for the details we know."""
    lines = []
    if video_id:
        lines.append(f'video_id: "{video_id}"')
    if channel:
        lines.append(f"channel: {json.dumps(channel, ensure_ascii=False)}")
    if duration:
        # length is for reading, length_seconds is for sorting
        lines.append(f'length: "{stamp(duration)[1:-1]}"')
        lines.append(f"length_seconds: {int(duration)}")
    return "".join(f"{line}\n" for line in lines)


def build_content(title, url, summary, tags="youtube, summary", **details):
    """Return the full note text: frontmatter, # heading, then the summary.
    details are the optional video_id, channel and duration."""
    safe_title = title.replace('"', "'")
    content = f"""---
title: "{safe_title}"
source: {url}
{video_properties(**details)}date: {date.today()}
tags: [{tags}]
---

# {title}

{summary}
"""
    return content


def save_md(title, url, summary, folder=None, tags=(), **details):
    """Main function: pick the folder, create it if needed,
    build the content, write the file, return the path.
    Extra tags are added after the default youtube/summary ones."""
    folder = Path(folder or get_output_dir()).expanduser()
    all_tags = list(dict.fromkeys(["youtube", "summary", *tags]))
    content = build_content(title, url, summary, tags=", ".join(all_tags), **details)
    return write_note(folder, clean_filename(title), content)


def save_transcript(title, url, transcript, folder=None, **details):
    """Backup for when summarizing fails: save the raw transcript
    so the run isn't wasted."""
    folder = Path(folder or get_output_dir()).expanduser()
    content = build_content(
        title, url, transcript, tags="youtube, transcript", **details
    )
    return write_note(folder, f"{clean_filename(title)} (transcript)", content)
