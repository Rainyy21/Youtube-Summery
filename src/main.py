import argparse

import cache
from config import get_output_dir, set_output_dir
from notes import find_note
from transcript import find_video_id, get_video_id, get_info, get_transcript
from save import save_md, save_transcript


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
            raise SystemExit("Couldn't get a transcript for this video.")

    # a title with no length is a stream that's still live, so don't keep it
    still_live = title and not duration
    if video_id and not still_live:
        cache.save(video_id, title, duration, channel, tran)

    details = {"video_id": video_id, "channel": channel, "duration": duration}
    return title or get_video_id(url), tran, details


def run(url, retry=False):
    """Link in, note out. retry summarizes even if there's already a note."""
    cache.save_last(url)
    video_id = find_video_id(url)

    if video_id and not retry:
        if note := find_note(get_output_dir(), video_id, "summary"):
            print(f"Already summarized: {note}")
            print("To summarize it again, run: ytsum --retry")
            return

    # imported here so the commands and check above work without an API key
    from summery import summarize, link_timestamps

    title, tran, details = load_video(url, video_id)

    try:
        summar, tags = summarize(tran)
        summar = link_timestamps(summar, get_video_id(url), details["duration"])
        path = save_md(title, url, summar, tags=tags, **details)
        print(f"Saved to {path}")

    except Exception as e:
        # catch everything: getting the transcript can be slow, so never lose it
        path = video_id and find_note(get_output_dir(), video_id, "transcript")
        if not path:  # failing again shouldn't make another copy
            path = save_transcript(title, url, tran, **details)
        raise SystemExit(
            f"Summary failed: {e}\nTranscript saved to {path}\n"
            "To try again, run: ytsum --retry"
        ) from e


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
