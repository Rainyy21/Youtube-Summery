import os
import re
from pathlib import Path

from transcript import find_video_id


def read_properties(path):
    """Return a note's frontmatter as {name: text}, or {} if it has none.
    A list written one item per line is joined with spaces."""
    properties = {}
    name = None
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as file:
            if file.readline().strip() != "---":
                return {}
            for line in file:  # stops at the closing ---, so the body isn't read
                line = line.rstrip()
                if line == "---":
                    return properties
                if line.startswith((" ", "\t", "-")):
                    if name:
                        properties[name] += " " + line.strip(" \t-")
                elif ":" in line:
                    name, value = line.split(":", 1)
                    properties[name] = value.strip()
    except OSError:
        pass
    return {}


def note_kind(properties):
    """'summary' or 'transcript' for notes ytsum made, None for any other note."""
    tags = re.findall(r"[\w/-]+", properties.get("tags", ""))
    if "youtube" not in tags:
        return None
    # check summary first: the model can pick "transcript" as a topic tag
    for kind in ("summary", "transcript"):
        if kind in tags:
            return kind
    return None


def find_note(folder, video_id, kind):
    """Return the path of this video's note in folder or its subfolders, or None."""
    for root, dirs, files in os.walk(Path(folder).expanduser()):
        # skip .trash and .obsidian, a deleted note shouldn't count
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for file in files:
            if not file.endswith(".md"):
                continue
            path = Path(root, file)
            properties = read_properties(path)
            if note_kind(properties) != kind:
                continue
            # notes from older versions have no video_id, only the source link
            found = properties.get("video_id") or find_video_id(
                properties.get("source", "").strip("'\"")
            )
            if found and found.strip("'\"") == video_id:
                return path
    return None
