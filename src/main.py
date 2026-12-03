import argparse
from dataclasses import dataclass
from pathlib import Path

import cache
from config import get_output_dir, set_output_dir
from notes import find_note
from transcript import find_video_id, get_video_id, get_info, get_transcript
from save import save_md, save_transcript


class NoTranscriptError(Exception):
    """Neither YouTube's captions nor Whisper gave a transcript."""


@dataclass
class VideoResult:
    """What happened to one video.
    status is "summarized", "skipped" (already had a note) or "failed".
    path is the summary note, the existing note, or the saved transcript;
    it's None only when there was no transcript to save."""

    status: str
    path: Path | None = None
    error: Exception | None = None


def load_video(url, video_id):
    """Return (title, transcript, details), from the cache when possible."""
    saved = cache.load(video_id) if video_id else {}
    title = saved.get("title")
    duration = saved.get("duration")
    channel = saved.get("channel")
    if not title:
        title, duration, channel = get_info(url)
    print(f"Working on: {title or get_video_id(url)}")

    tran = saved.get("transcript")
    if tran:
        print("Using the saved transcript.")
    else:
        tran = get_transcript(url)
        if not tran:
            raise NoTranscriptError("Couldn't get a transcript for this video.")

    # a title with no length is a stream that's still live, so don't keep it
    still_live = title and not duration
    if video_id and not still_live:
        cache.save(video_id, title, duration, channel, tran)

    details = {"video_id": video_id, "channel": channel, "duration": duration}
    return title or get_video_id(url), tran, details


def summarize_video(url, retry=False):
    """Summarize one video and return a VideoResult. Never exits the program,
    so a batch can carry on after a failure.
    retry summarizes even if there's already a note."""
    video_id = find_video_id(url)

    if video_id and not retry:
        if note := find_note(get_output_dir(), video_id, "summary"):
            return VideoResult("skipped", note)

    # imported here so the commands and check above work without an API key
    from summery import summarize, link_timestamps

    try:
        title, tran, details = load_video(url, video_id)
    except NoTranscriptError as e:
        return VideoResult("failed", error=e)

    try:
        summar, tags = summarize(tran)
        summar = link_timestamps(summar, get_video_id(url), details["duration"])
        return VideoResult("summarized", save_md(title, url, summar, tags=tags, **details))

    except Exception as e:
        # catch everything: getting the transcript can be slow, so never lose it
        path = video_id and find_note(get_output_dir(), video_id, "transcript")
        if not path:  # failing again shouldn't make another copy
            path = save_transcript(title, url, tran, **details)
        return VideoResult("failed", path, e)


def run(url, retry=False):
    """Link in, note out. Prints the result, and exits with an error on failure."""
    cache.save_last(url)
    result = summarize_video(url, retry)

    if result.status == "skipped":
        print(f"Already summarized: {result.path}")
        print("To summarize it again, run: ytsum --retry")
    elif result.status == "summarized":
        print(f"Saved to {result.path}")
    elif result.path is None:
        raise SystemExit(str(result.error)) from result.error
    else:
        raise SystemExit(
            f"Summary failed: {result.error}\nTranscript saved to {result.path}\n"
            "To try again, run: ytsum --retry"
        ) from result.error


def main():
    parser = argparse.ArgumentParser(
        description="Summarize YouTube videos into Markdown notes."
    )
    parser.add_argument("url", nargs="?", help="YouTube link to summarize")
    parser.add_argument(
        "--retry",
        action="store_true",
        help="summarize again from the saved transcript (default: the last link used)",
    )
    parser.add_argument(
        "--playlist", metavar="URL", help="summarize every video in a playlist"
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="don't ask before summarizing a big playlist",
    )
    parser.add_argument(
        "--set-output", metavar="FOLDER", help="change where notes are saved"
    )
    parser.add_argument(
        "--show-output", action="store_true", help="show the current save folder"
    )
    args = parser.parse_args()

    if args.set_output:
        print(f"Save location set to: {set_output_dir(args.set_output)}")
    elif args.show_output:
        print(f"Notes are saved to: {get_output_dir()}")
    elif args.playlist:
        import batch  # here, not at the top: batch imports main

        failed = batch.summarize_playlist(args.playlist, yes=args.yes)
        raise SystemExit(1 if failed else 0)
    elif args.retry:
        url = args.url or cache.load_last()
        if not url:
            raise SystemExit("Nothing to retry yet. Give a YouTube link first.")
        run(url, retry=True)
    elif args.url:
        run(args.url)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
