import json

import pytest

import cache

ID = "dQw4w9WgXcQ"


def test_save_then_load():
    cache.save(ID, "Título", 600, "Canal", "[0:01] olá")
    assert cache.load(ID) == {
        "title": "Título",
        "duration": 600,
        "channel": "Canal",
        "transcript": "[0:01] olá",
    }


def test_load_missing():
    assert cache.load(ID) == {}


@pytest.mark.parametrize(
    "content", [b"", b"not json", b"[]", b"null", b"{}", b"\xff\xfe\x00", b'{"transcript": ""}']
)
def test_load_broken_file_is_a_miss(fake_cache_dir, content):
    fake_cache_dir.mkdir()
    (fake_cache_dir / f"{ID}.json").write_bytes(content)
    assert cache.load(ID) == {}


def test_save_leaves_no_temp_file(fake_cache_dir):
    cache.save(ID, "t", 1, "c", "old")
    cache.save(ID, "t", 1, "c", "new")
    assert [p.name for p in fake_cache_dir.iterdir()] == [f"{ID}.json"]
    assert json.loads((fake_cache_dir / f"{ID}.json").read_text())["transcript"] == "new"


def test_last_url():
    assert cache.load_last() is None
    cache.save_last("first")
    cache.save_last("second")
    assert cache.load_last() == "second"


def test_unwritable_cache_only_warns(fake_cache_dir, capsys):
    fake_cache_dir.write_text("a file where the folder should be")
    cache.save(ID, "t", 1, "c", "text")
    cache.save_last("url")
    assert "Couldn't write to the cache" in capsys.readouterr().out
    assert cache.load(ID) == {}
    assert cache.load_last() is None
