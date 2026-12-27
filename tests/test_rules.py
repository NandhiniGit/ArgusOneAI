import re
import sys

import pytest

from core import models, tools
from core.config import ROOT, settings
from core.documents import parse_document
from core.state import item
from nodes import t06_official, t16_shield, t17_front_door, t18_approval, t19_fact_check, t20_risk


def test_risk_maths_and_official_domains():
    assert t20_risk.risk_score(9, 7, 8) == (8.2, "High")
    assert t06_official.is_official("https://www.bis.doc.gov/x", [".gov"])
    assert not t06_official.is_official("https://gov.news.com/x", [".gov"])


def test_private_data_and_unknown_role():
    assert t17_front_door.sample({"question": "risk for card 4111 1111 1111 1111"})["blocked"]
    out = t17_front_door.sample({"question": "supply risk, mail me a@b.com", "role": "root"})
    assert out["role"] == "viewer" and "a@b.com" not in out["question"]


def test_shield_fails_closed(monkeypatch):
    def down(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(t16_shield, "ask", down)
    assert t16_shield.live({"evidence": [item("N-1", "news", "t", "u", "normal text")]})["safe"] == []


def test_planted_false_fact_is_removed():
    report = {"summary": "s", "actions": [], "uncertain": [], "facts": [{"text": "made up", "sources": ["X-9"]}]}
    out = t19_fact_check.sample({"report": report})
    assert out["checks"]["removed"] == ["made up"] and out["report"]["facts"] == []


def test_unknown_risk_still_needs_approval():
    assert t18_approval.needs_approval({"report": {"actions": [1]}, "risk": {"level": "Unknown", "score": 0}})


def test_bad_files_and_urls():
    with pytest.raises(ValueError):
        parse_document("title: no labels\n---\nbody")
    assert parse_document("id: D\ntitle: t\nstatus: current\naccess: boss\nsupplier: s\n---\nx")["access"] == "director"
    assert not tools.is_public_url("http://127.0.0.1/admin") and not tools.is_public_url("file:///etc/passwd")
    text = "Found 1 search results:\n\n1. A title\n   URL: https://x.com/a\n   Summary: Hello\n"
    assert tools.parse_search(text) == [{"title": "A title", "url": "https://x.com/a", "text": "Hello"}]


def test_every_part_has_two_prompt_versions():
    for n in range(4, 23):
        for version in (1, 2):
            assert models.prompt(f"t{n:02d}_v{version}")
    assert "a gap" in models.prompt("t15", missing="a gap")


def test_mcp_failure_is_reported(monkeypatch):
    monkeypatch.setitem(settings()["mcp"]["servers"], "time",
                        {"command": sys.executable, "args": ["-c", "raise SystemExit(1)"]})
    with pytest.raises(tools.ToolError):
        tools.call("time", "get_current_time", timezone="UTC")


def test_no_secrets_in_repository():
    assert ".env" in (ROOT / ".gitignore").read_text().split()
    for path in ROOT.rglob("*"):
        if path.is_file() and path.suffix in {".py", ".yaml", ".md", ".json", ".txt", ".example"}:
            if not {".venv", "venv"} & set(path.parts):
                assert not re.search(r"sk-[A-Za-z0-9_-]{20,}", path.read_text(errors="ignore")), path
