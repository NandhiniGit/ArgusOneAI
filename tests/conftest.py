import pytest

from core.config import settings
from nodes import t18_approval


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setitem(settings()["rag"], "index_dir", str(tmp_path))
    monkeypatch.setattr(t18_approval, "ask_human", lambda payload: "approve")
