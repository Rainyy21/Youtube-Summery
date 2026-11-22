from types import SimpleNamespace

import pytest
import yt_dlp
from youtube_transcript_api import TranscriptsDisabled

import transcript
from transcript import (
    chunk_text,
    clean_transcript,
    find_video_id,
    get_info,
    get_title,
    get_transcript,
    get_video_id,
    stamp,
)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s",
        "https://youtu.be/dQw4w9WgXcQ",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ",
        "https://www.youtube.com/embed/dQw4w9WgXcQ",
        "https://www.youtube.com/live/dQw4w9WgXcQ?si=abc",
        "dQw4w9WgXcQ",
    ],
)
def test_get_video_id(url):
    assert get_video_id(url) == "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "url",
    [
        "dQw4w9WgXcQ",
        " https://youtu.be/dQw4w9WgXcQ?si=abc ",
        "youtube.com/watch?v=dQw4w9WgXcQ",
        "https://m.youtube.com/watch?app=desktop&v=dQw4w9WgXcQ",
        "https://music.youtube.com/watch?v=dQw4w9WgXcQ&list=RDabc",
        "https://www.youtube.com/?v=dQw4w9WgXcQ",
        "https://www.youtube.com/live/dQw4w9WgXcQ",
        "https://www.youtube.com/v/dQw4w9WgXcQ",
        "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
    ],
)
def test_find_video_id(url):
    assert find_video_id(url) == "dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "hello",
        "../../../etc/passwd",
        "https://www.tiktok.com/embed/7123456789012345678",
        "https://vimeo.com/1?v=dQw4w9WgXcQ",
        "https://notyoutube.com/watch?v=dQw4w9WgXcQ",
        "https://example.com/?next=https://youtu.be/dQw4w9WgXcQ",
        "https://www.youtube.com/watch?rev=dQw4w9WgXcQ",
        "https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1",
        "https://youtu.be/dQw4w9WgXcQtoolong",
    ],
)
def test_find_video_id_rejects_others(url):
    assert find_video_id(url) is None


def test_ydl_never_loads_a_whole_playlist(monkeypatch):
    seen = []

    def fake(opts):
        seen.append(opts)
        raise yt_dlp.utils.DownloadError("stop here")

    monkeypatch.setattr(yt_dlp, "YoutubeDL", fake)
    get_info("url")
    with pytest.raises(yt_dlp.utils.DownloadError):
        transcript.transscript_url("url")
    assert [opts.get("noplaylist") for opts in seen] == [True, True]


class FakeYDL:
    """Stands in for yt_dlp.YoutubeDL so no network is used."""

    def __init__(self, info=None, error=None):
        self.info = info
        self.error = error

    def __call__(self, opts):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=False):
        if self.error:
            raise self.error
        return self.info


def test_get_title(monkeypatch):
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL(info={"title": "Cool Video"}))
    assert get_title("url") == "Cool Video"


def test_get_title_missing(monkeypatch):
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL(info={}))
    assert get_title("url") == ""


def test_get_info(monkeypatch):
    info = {"title": "Cool Video", "duration": 4059, "channel": "Cool Channel"}
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL(info=info))
    assert get_info("url") == ("Cool Video", 4059, "Cool Channel")


def test_get_info_uses_uploader_without_channel(monkeypatch):
    info = {"title": "Clip", "duration": 5, "uploader": "Someone"}
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL(info=info))
    assert get_info("url") == ("Clip", 5, "Someone")


def test_get_info_download_error(monkeypatch):
    error = yt_dlp.utils.DownloadError("nope")
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL(error=error))
    assert get_info("url") == ("", None, "")


def test_get_title_download_error(monkeypatch):
    error = yt_dlp.utils.DownloadError("nope")
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL(error=error))
    assert get_title("url") == ""


def fake_api(snippets=None, error=None):
    class FakeApi:
        def fetch(self, video_id, languages):
            if error:
                raise error
            return [SimpleNamespace(text=t, start=i * 5.0) for i, t in enumerate(snippets)]

    return FakeApi


def test_get_transcript_from_youtube(monkeypatch):
    monkeypatch.setattr(transcript, "YouTubeTranscriptApi", fake_api(["hello", "world"]))
    monkeypatch.setattr(transcript, "transscript_url", lambda url: pytest.fail("should not use whisper"))
    assert get_transcript("https://youtu.be/dQw4w9WgXcQ") == "[0:00] hello\n[0:05] world"


def test_get_transcript_falls_back_to_whisper(monkeypatch):
    api = fake_api(error=TranscriptsDisabled("dQw4w9WgXcQ"))
    monkeypatch.setattr(transcript, "YouTubeTranscriptApi", api)
    monkeypatch.setattr(transcript, "transscript_url", lambda url: "from whisper")
    assert get_transcript("https://youtu.be/dQw4w9WgXcQ") == "from whisper"


def test_get_transcript_returns_none_when_everything_fails(monkeypatch):
    api = fake_api(error=TranscriptsDisabled("dQw4w9WgXcQ"))
    monkeypatch.setattr(transcript, "YouTubeTranscriptApi", api)

    def broken(url):
        raise yt_dlp.utils.DownloadError("nope")

    monkeypatch.setattr(transcript, "transscript_url", broken)
    assert get_transcript("https://youtu.be/dQw4w9WgXcQ") is None


def test_get_transcript_empty_is_none(monkeypatch):
    monkeypatch.setattr(transcript, "YouTubeTranscriptApi", fake_api([]))
    assert get_transcript("https://youtu.be/dQw4w9WgXcQ") is None


@pytest.mark.parametrize(
    "seconds, expected",
    [(0, "[0:00]"), (75.9, "[1:15]"), (3725, "[1:02:05]")],
)
def test_stamp(seconds, expected):
    assert stamp(seconds) == expected


def test_clean_transcript_keeps_timestamps():
    raw = "[0:01] [Music] um so I think &amp; that\n\n[0:04] >> uh ok"
    assert clean_transcript(raw) == "[0:01] so I think & that\n[0:04] ok"


def test_clean_transcript_keeps_repeated_words():
    # "dash dash name" is the --name flag, so repeats must stay
    raw = "[46:24] which is dash dash name"
    assert clean_transcript(raw) == raw


def test_chunk_text_short_is_one_chunk():
    assert chunk_text("short text", max_chars=100) == ["short text"]


def test_chunk_text_splits_on_lines():
    lines = [f"[0:{i:02d}] line number {i}" for i in range(50)]
    text = "\n".join(lines)
    chunks = chunk_text(text, max_chars=100)
    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)
    assert "\n".join(chunks) == text  # nothing lost, no line cut in half


def test_chunk_text_splits_long_line_by_words():
    text = "word " * 100
    chunks = chunk_text(text, max_chars=50)
    assert all(len(c) <= 50 for c in chunks)
    assert " ".join(chunks) == text.strip()
