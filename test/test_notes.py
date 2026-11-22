import pytest

from notes import find_note
from save import save_md, save_transcript

ID = "dQw4w9WgXcQ"
URL = f"https://youtu.be/{ID}"


def write(path, properties):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{properties}\n---\n\nbody\n", encoding="utf-8")
    return path


def test_finds_new_note(tmp_path):
    path = save_md("Vid", "any link", "s", folder=tmp_path, video_id=ID)
    assert find_note(tmp_path, ID, "summary") == path


def test_finds_note_from_before_video_id_existed(tmp_path):
    path = save_md("Vid", f"https://www.youtube.com/watch?v={ID}&t=4s", "s", folder=tmp_path)
    assert find_note(tmp_path, ID, "summary") == path


def test_finds_note_in_subfolder(tmp_path):
    path = save_md("Vid", URL, "s", folder=tmp_path / "Courses" / "Python")
    assert find_note(tmp_path, ID, "summary") == path


@pytest.mark.parametrize(
    "properties",
    [
        f"video_id: {ID}\ntags:\n  - youtube\n  - summary",  # how Obsidian rewrites it
        f"tags:\n- youtube\n- summary\nsource: {URL}",
        f"source: '{URL}'\ntags: [\"youtube\", \"summary\"]",
        f"aliases:\n  - x\nvideo_id: '{ID}'\ntags: [youtube, summary, transcript]",
    ],
)
def test_finds_edited_note(tmp_path, properties):
    path = write(tmp_path / "note.md", properties)
    assert find_note(tmp_path, ID, "summary") == path


@pytest.mark.parametrize(
    "properties",
    [
        f"source: {URL}\ntags: [clippings]",  # e.g. Obsidian Web Clipper
        f"source: {URL}\ntags: [summary]",
        f"source: {URL}",
        "source: https://youtu.be/aaaaaaaaaaa\ntags: [youtube, summary]",
        f"related: {URL}\ntags: [youtube, summary]",
    ],
)
def test_ignores_other_notes(tmp_path, properties):
    write(tmp_path / "note.md", properties)
    assert find_note(tmp_path, ID, "summary") is None


def test_transcript_is_not_a_summary(tmp_path):
    path = save_transcript("Vid", URL, "words", folder=tmp_path)
    assert find_note(tmp_path, ID, "summary") is None
    assert find_note(tmp_path, ID, "transcript") == path


def test_summary_with_transcript_tag_is_not_a_transcript(tmp_path):
    save_md("Vid", URL, "s", folder=tmp_path, tags=["transcript"])
    assert find_note(tmp_path, ID, "transcript") is None


@pytest.mark.parametrize("hidden", [".trash", ".obsidian"])
def test_ignores_hidden_folders(tmp_path, hidden):
    save_md("Vid", URL, "s", folder=tmp_path / hidden)
    assert find_note(tmp_path, ID, "summary") is None


def test_ignores_body_and_unclosed_frontmatter(tmp_path):
    fields = f"source: {URL}\ntags: [youtube, summary]\n"
    (tmp_path / "body.md").write_text("# Note\n" + fields)
    (tmp_path / "open.md").write_text("---\n" + fields)
    assert find_note(tmp_path, ID, "summary") is None


def test_unreadable_notes_dont_stop_the_search(tmp_path):
    (tmp_path / "binary.md").write_bytes(b"\xff\xfe\x00")
    (tmp_path / "broken-link.md").symlink_to(tmp_path / "gone")
    path = save_md("Vid", URL, "s", folder=tmp_path)
    assert find_note(tmp_path, ID, "summary") == path


def test_missing_folder(tmp_path):
    assert find_note(tmp_path / "nope", ID, "summary") is None
