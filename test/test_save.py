import json
from datetime import date

import pytest

import config
from save import build_content, clean_filename, save_md, save_transcript, unique_path


def test_removes_bad_characters():
    assert clean_filename("What is AI?") == "What is AI"
    assert clean_filename("???") == "untitled"
    assert clean_filename("a" * 300) == "a" * 100
    assert clean_filename("  .Titles.    ") == "Titles"
    assert clean_filename("What is Ai? | part 1/3") == "What is Ai  part 13"


def test_clean_filename_replaces_newlines_and_tabs():
    assert clean_filename("line one\nline\ttwo") == "line one line two"


def test_clean_filename_strips_after_cutting():
    # cut lands on a space, which should be trimmed off
    assert clean_filename("abc def", max_length=4) == "abc"


@pytest.mark.parametrize("char", ["é", "日", "😀"])  # 2, 3 and 4 bytes each
@pytest.mark.parametrize("prefix", ["", "a", "ab", "abc"])  # moves where the cut lands
def test_clean_filename_caps_bytes(prefix, char):
    title = prefix + char * 300
    name = clean_filename(title, max_length=300)
    assert title.startswith(name)  # no broken character at the cut
    assert 196 < len(name.encode("utf-8")) <= 200


@pytest.mark.parametrize("title", ["日" * 85, "😀" * 70])
def test_long_titles_can_be_saved(tmp_path, title):
    for _ in range(2):  # the second save adds " (2)" to the name
        assert save_md(title, "u", "s", folder=tmp_path).exists()
        assert save_transcript(title, "u", "t", folder=tmp_path).exists()


def test_unique_path_counts_up(tmp_path):
    assert unique_path(tmp_path, "note") == tmp_path / "note.md"
    (tmp_path / "note.md").touch()
    assert unique_path(tmp_path, "note") == tmp_path / "note (2).md"
    (tmp_path / "note (2).md").touch()
    assert unique_path(tmp_path, "note") == tmp_path / "note (3).md"


def test_build_content_has_frontmatter_and_heading():
    content = build_content('Say "hi"', "https://youtu.be/abc", "the body", tags="a, b")
    assert content.startswith("---\n")
    assert "title: \"Say 'hi'\"" in content
    assert "source: https://youtu.be/abc" in content
    assert f"date: {date.today()}" in content
    assert "tags: [a, b]" in content
    assert '# Say "hi"' in content
    assert content.rstrip().endswith("the body")


def test_save_md_writes_file(tmp_path):
    path = save_md("My Video?", "https://youtu.be/abc", "summary text", folder=tmp_path)
    assert path == tmp_path / "My Video.md"
    text = path.read_text(encoding="utf-8")
    assert "summary text" in text
    assert "tags: [youtube, summary]" in text


def test_save_md_adds_extra_tags_without_duplicates(tmp_path):
    path = save_md("t", "u", "s", folder=tmp_path, tags=["ai", "youtube", "python"])
    assert "tags: [youtube, summary, ai, python]" in path.read_text()


def test_save_md_creates_missing_folder(tmp_path):
    folder = tmp_path / "deep" / "notes"
    path = save_md("t", "u", "s", folder=folder)
    assert path.parent == folder
    assert path.exists()


def test_save_md_does_not_overwrite(tmp_path):
    first = save_md("Same", "u", "one", folder=tmp_path)
    second = save_md("Same", "u", "two", folder=tmp_path)
    assert first != second
    assert "one" in first.read_text()
    assert "two" in second.read_text()


def test_save_md_uses_config_folder_by_default(tmp_path, monkeypatch):
    monkeypatch.setattr("save.get_output_dir", lambda: str(tmp_path))
    path = save_md("t", "u", "s")
    assert path.parent == tmp_path


def test_build_content_has_video_details():
    content = build_content(
        "t", "u", "s", video_id="dQw4w9WgXcQ", channel="Some Channel", duration=4059
    )
    assert 'video_id: "dQw4w9WgXcQ"' in content
    assert 'channel: "Some Channel"' in content
    assert 'length: "1:07:39"' in content  # quoted, or YAML reads it as a number
    assert "length_seconds: 4059" in content


def test_build_content_leaves_out_unknown_details():
    content = build_content("t", "u", "s", video_id=None, channel="", duration=None)
    assert "video_id" not in content
    assert "channel" not in content
    assert "length" not in content


@pytest.mark.parametrize("channel", ['The "Best"', "C:\\Users", "a: b # c", "two\nlines", "日本"])
def test_build_content_escapes_channel(channel):
    content = build_content("t", "u", "s", channel=channel)
    line = next(x for x in content.splitlines() if x.startswith("channel: "))
    assert json.loads(line.removeprefix("channel: ")) == channel


def test_save_transcript_has_video_details(tmp_path):
    path = save_transcript("t", "u", "words", folder=tmp_path, channel="Chan", duration=65)
    text = path.read_text()
    assert 'channel: "Chan"' in text and 'length: "1:05"' in text


def test_save_transcript(tmp_path):
    path = save_transcript("Vid", "u", "raw words", folder=tmp_path)
    assert path.name == "Vid (transcript).md"
    text = path.read_text()
    assert "raw words" in text
    assert "tags: [youtube, transcript]" in text
