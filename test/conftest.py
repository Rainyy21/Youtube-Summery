import os
import sys
from pathlib import Path

import pytest

# let tests do `from save import ...` like main.py does
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

# summery.py exits on import without a key; tests never hit the real API
os.environ.setdefault("OPENROUTER_API_KEY", "test-key")


@pytest.fixture(autouse=True)
def fake_cache_dir(tmp_path, monkeypatch):
    # never touch the real ~/.cache folder
    import cache

    path = tmp_path / "cache"
    monkeypatch.setattr(cache, "CACHE_DIR", path)
    return path
