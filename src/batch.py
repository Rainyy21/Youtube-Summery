"""
batch.py — summarize every video in a YouTube playlist.

fetch_info asks yt-dlp for the playlist, build_playlist turns that into
a list of VideoJobs, run_batch summarizes them one by one, and
print_report says what happened. main.py calls summarize_playlist.
"""

from __future__ import annotations
from dataclasses import dataclass, field

import yt_dlp


from main import VideoResult, summarize_video
from transcript import find_video_id


@dataclass
class VideoJob:
    video_id: str
    url: str
    title: str
    playlist_title: str | None = None
    playlist_index: int | None = None  # position in the playlist (1-based)


@dataclass
class PlaylistInfo:
    title: str
    url: str
    jobs: list[VideoJob] = field(default_factory=list)


def fetch_info(url: str) -> dict:
    """Ask yt-dlp for the playlist's details and its list of videos.
    One request, no downloading, no per-video lookups.
    Raise SystemExit with a clear message if the link doesn't work"""

    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": "in_playlist",
    }

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        raise SystemExit(f"Couldn't read that playlist: {e}")
    return info


UNAVAILABLE = {"[Private video]", "[Deleted video]"}


def build_playlist(url: str, info: dict) -> PlaylistInfo:
    """Turn fetch_info's answer into a PlaylistInfo.

    - playlist title is info["title"]
    - videos are in info["entries"]; each entry is a dict with
      "id", "title" and "duration" (entries can also be None)
    - skip entries with no id, or whose title is in UNAVAILABLE
    - playlist_index counts from 1 and counts skipped ones too,
      so the number matches the position on YouTube
    - build each url from the id, not the entry's own url
    """
    if info.get("_type") != "playlist":
        raise SystemExit("That link isn't a playlist.")
    playlist = PlaylistInfo(title=info.get("title") or "Playlist", url=url)

    for index, entry in enumerate(info.get("entries") or [], start=1):
        if entry is None:
            continue
        video_id = find_video_id(entry.get("id") or "")
        title = entry.get("title") or ""
        if video_id is None or title in UNAVAILABLE:
            continue
        video_url = f"https://www.youtube.com/watch?v={video_id}"
        playlist.jobs.append(
            VideoJob(video_id, video_url, title, playlist.title, index)
        )
    return playlist


def all_models_off() -> bool:
    """True when every model in summery.PROVIDER has been turned off
    (bad key, no credits), so there's no point trying more videos."""
    import summery  # imported here, like main.py does

    return not any(p["on"] for p in summery.PROVIDER)


def run_batch(playlist: PlaylistInfo) -> list[tuple[VideoJob, VideoResult]]:
    """Summarize each video in order and return (job, result) pairs.

    - print progress like "[3/24] Video title"
    - one failed video must not stop the others
    - stop early if all_models_off() becomes True
    - on Ctrl-C, stop after printing a message, and still return
      the results so far (the index note will need them)
    """
    results = []
    try:
        for number, job in enumerate(playlist.jobs, start=1):
            print(f"[{number}/{len(playlist.jobs)}] {job.title}")
            result = summarize_video(job.url)
            results.append((job, result))
            if all_models_off():
                print("Every model is turned off (bad key or no credits), stopping.")
                break
    except KeyboardInterrupt:
        print("Stopped.")
    return results


def print_report(playlist: PlaylistInfo, results) -> bool:
    """Print counts of summarized / skipped / failed / not reached,
    list each failed video with its error, and say that running the
    same command again retries the failures.
    Return True if anything failed or wasn't reached."""
    counts = {"summarized": 0, "skipped": 0, "failed": 0}
    for _job, result in results:
        counts[result.status] += 1
    not_reached = len(playlist.jobs) - len(results)

    print()
    print(f"Done: {playlist.title}")
    print(f"  summarized:  {counts['summarized']}")
    print(f"  skipped:     {counts['skipped']} (already had a note)")
    print(f"  failed:      {counts['failed']}")
    print(f"  not reached: {not_reached}")

    failed = [(job, result) for job, result in results if result.status == "failed"]
    if failed:
        print()
        print("Failed videos:")
        for job, result in failed:
            print(f"  [{job.playlist_index}] {job.title}: {result.error}")

    if failed or not_reached:
        print()
        print("Run the same command again to retry; finished videos are skipped.")
        return True
    return False


CONFIRM_OVER = 10  # ask before summarizing more videos than this


def confirm(question: str) -> bool:
    """Ask a yes/no question; anything but y/yes (or no input at all) is no."""
    try:
        answer = input(f"{question} [y/N] ")
    except EOFError:
        return False
    return answer.strip().lower() in ("y", "yes")


def summarize_playlist(url: str, yes: bool = False) -> bool:
    """The whole thing: fetch, build, confirm, run, report.
    yes skips the question asked for big playlists.
    Returns True if anything failed. main.py calls this."""
    playlist = build_playlist(url, fetch_info(url))
    print(f"{playlist.title}: {len(playlist.jobs)} videos")
    if not playlist.jobs:
        return False
    if len(playlist.jobs) > CONFIRM_OVER and not yes:
        if not confirm(f"Summarize all {len(playlist.jobs)} videos?"):
            print("Cancelled.")
            return False
    results = run_batch(playlist)
    return print_report(playlist, results)
