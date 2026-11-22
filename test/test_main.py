import sys

import pytest

import cache
import main
import save
import summery

URL = "https://youtu.be/dQw4w9WgXcQ"


@pytest.fixture(autouse=True)
def fake_video(tmp_path, monkeypatch):
    # no network, and never write to the real notes folder
    monkeypatch.setattr(main, "get_info", lambda url: ("My Video", 600, "My Channel"))
    monkeypatch.setattr(main, "get_output_dir", lambda: str(tmp_path))
    monkeypatch.setattr(main, "get_transcript", lambda url: "[0:05] raw words")
    monkeypatch.setattr(save, "get_output_dir", lambda: str(tmp_path))


def test_run_saves_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(summery, "summarize", lambda text: ("- point [0:05]", ["ai"]))
    main.run(URL)
    note = (tmp_path / "My Video.md").read_text()
    assert "[0:05](https://youtu.be/dQw4w9WgXcQ?t=5)" in note


def test_run_saves_transcript_when_all_models_fail(tmp_path, monkeypatch):
    def fail(text):
        raise summery.SummaryError("All models failed.")

    monkeypatch.setattr(summery, "summarize", fail)
    with pytest.raises(SystemExit) as stopped:
        main.run(URL)
    assert stopped.value.code  # anything truthy is a failing exit status
    assert "All models failed." in str(stopped.value)
    assert "raw words" in (tmp_path / "My Video (transcript).md").read_text()


@pytest.mark.parametrize("step", ["summarize", "link_timestamps"])
def test_run_saves_transcript_on_unexpected_error(tmp_path, monkeypatch, step):
    def fail(*args):
        raise TypeError("surprise")

    monkeypatch.setattr(summery, "summarize", lambda text: ("summary", []))
    monkeypatch.setattr(summery, step, fail)
    with pytest.raises(SystemExit, match="surprise"):
        main.run(URL)
    assert (tmp_path / "My Video (transcript).md").exists()


def test_run_saves_transcript_when_note_cant_be_written(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("write failed")

    monkeypatch.setattr(summery, "summarize", lambda text: ("summary", []))
    monkeypatch.setattr(main, "save_md", fail)
    with pytest.raises(SystemExit, match="write failed"):
        main.run(URL)
    assert (tmp_path / "My Video (transcript).md").exists()


@pytest.fixture
def works(monkeypatch):
    """Summarizing works. Returns the transcripts it was given."""
    given = []
    monkeypatch.setattr(summery, "summarize", lambda text: given.append(text) or ("summary", []))
    return given


def break_summary(monkeypatch):
    def fail(text):
        raise summery.SummaryError("All models failed.")

    monkeypatch.setattr(summery, "summarize", fail)


def no_fetching(monkeypatch):
    monkeypatch.setattr(main, "get_info", lambda url: pytest.fail("fetched info again"))
    monkeypatch.setattr(main, "get_transcript", lambda url: pytest.fail("fetched transcript again"))


def test_run_adds_video_details(tmp_path, works):
    main.run(URL)
    note = (tmp_path / "My Video.md").read_text()
    assert 'video_id: "dQw4w9WgXcQ"' in note
    assert 'channel: "My Channel"' in note
    assert "length_seconds: 600" in note


def test_failed_transcript_note_has_video_details(tmp_path, monkeypatch):
    break_summary(monkeypatch)
    with pytest.raises(SystemExit, match="ytsum --retry"):
        main.run(URL)
    assert 'channel: "My Channel"' in (tmp_path / "My Video (transcript).md").read_text()


def test_transcript_is_cached_before_summarizing(monkeypatch):
    def interrupted(text):
        raise KeyboardInterrupt

    monkeypatch.setattr(summery, "summarize", interrupted)
    with pytest.raises(KeyboardInterrupt):
        main.run(URL)
    assert cache.load("dQw4w9WgXcQ")["transcript"] == "[0:05] raw words"


@pytest.mark.parametrize("retry", [False, True])
def test_after_failure_uses_cache(tmp_path, monkeypatch, retry):
    break_summary(monkeypatch)
    with pytest.raises(SystemExit):
        main.run(URL)

    no_fetching(monkeypatch)
    monkeypatch.setattr(summery, "summarize", lambda text: (text, []))
    main.run(URL, retry=retry)
    note = (tmp_path / "My Video.md").read_text()
    assert "raw words" in note and 'channel: "My Channel"' in note


def test_failing_again_doesnt_copy_the_transcript(tmp_path, monkeypatch):
    break_summary(monkeypatch)
    for _ in range(3):
        with pytest.raises(SystemExit, match="Transcript saved to"):
            main.run(URL, retry=True)
    assert len(list(tmp_path.glob("*.md"))) == 1


@pytest.mark.parametrize(
    "again",
    [URL, "dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&list=PLabc"],
)
def test_already_summarized_is_skipped(tmp_path, monkeypatch, works, capsys, again):
    main.run(URL)
    no_fetching(monkeypatch)
    main.run(again)
    assert len(works) == 1
    assert len(list(tmp_path.glob("*.md"))) == 1
    assert "Already summarized" in capsys.readouterr().out


def test_already_summarized_needs_no_api_key(monkeypatch, works):
    main.run(URL)
    monkeypatch.setitem(sys.modules, "summery", None)  # importing it would now fail
    main.run(URL)


def test_retry_summarizes_again_without_overwriting(tmp_path, monkeypatch, works):
    main.run(URL)
    no_fetching(monkeypatch)
    main.run(URL, retry=True)
    assert (tmp_path / "My Video.md").exists()
    assert (tmp_path / "My Video (2).md").exists()


def test_deleted_note_is_made_again_from_cache(tmp_path, monkeypatch, works):
    main.run(URL)
    (tmp_path / "My Video.md").unlink()
    no_fetching(monkeypatch)
    main.run(URL)
    assert (tmp_path / "My Video.md").exists()


def test_missing_title_is_fetched_again(tmp_path, monkeypatch, works):
    monkeypatch.setattr(main, "get_info", lambda url: ("", None, ""))
    main.run(URL)
    monkeypatch.setattr(main, "get_info", lambda url: ("Real Title", 60, "Chan"))
    monkeypatch.setattr(main, "get_transcript", lambda url: pytest.fail("fetched transcript again"))
    main.run(URL, retry=True)
    assert (tmp_path / "Real Title.md").exists()
    assert cache.load("dQw4w9WgXcQ")["title"] == "Real Title"


def test_live_stream_isnt_cached(monkeypatch, works):
    # no length means it's still streaming, so the transcript isn't finished
    monkeypatch.setattr(main, "get_info", lambda url: ("Live now", None, "Chan"))
    main.run(URL)
    assert cache.load("dQw4w9WgXcQ") == {}


def test_other_sites_arent_cached(fake_cache_dir, works):
    main.run("https://vimeo.com/12345")
    assert list(fake_cache_dir.glob("*.json")) == []


def test_broken_cache_doesnt_stop_run(tmp_path, fake_cache_dir, works):
    fake_cache_dir.write_text("a file where the folder should be")
    main.run(URL)
    assert (tmp_path / "My Video.md").exists()


@pytest.mark.parametrize(
    "args, expected",
    [
        ([URL], (URL, False)),
        ([URL, "--retry"], (URL, True)),
        (["--retry", URL], (URL, True)),
        (["--retry"], ("last link", True)),
    ],
)
def test_cli(monkeypatch, args, expected):
    cache.save_last("last link")
    ran = []
    monkeypatch.setattr(main, "run", lambda url, retry=False: ran.append((url, retry)))
    monkeypatch.setattr(sys, "argv", ["ytsum", *args])
    main.main()
    assert ran == [expected]


def test_cli_retry_with_nothing_to_retry(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ytsum", "--retry"])
    with pytest.raises(SystemExit, match="Nothing to retry"):
        main.main()


def test_retry_follows_the_latest_link_even_if_it_failed(monkeypatch, works):
    main.run(URL)
    monkeypatch.setattr(main, "get_transcript", lambda url: None)
    with pytest.raises(SystemExit):
        main.run("https://youtu.be/aaaaaaaaaaa")
    assert cache.load_last() == "https://youtu.be/aaaaaaaaaaa"
