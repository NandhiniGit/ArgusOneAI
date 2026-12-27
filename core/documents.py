"""Company files: header labels, a '---' line, then the text. Access rules live here."""
from __future__ import annotations

from pathlib import Path

REQUIRED = ("id", "title", "status", "access", "supplier")
ACCESS = {"viewer": 0, "analyst": 1, "director": 2}


def parse_document(text: str) -> dict:
    header, separator, body = text.partition("\n---")
    labels = {}
    for line in header.splitlines():
        key, colon, value = line.partition(":")
        if colon:
            labels[key.strip().lower()] = value.strip()
    missing = [key for key in REQUIRED if not labels.get(key)]
    if not separator or missing:
        raise ValueError(f"missing labels: {', '.join(missing) or '--- separator'}")
    if labels["access"] not in ACCESS:
        labels["access"] = "director"  # unknown access level gets the strictest one
    return {**{key: labels[key] for key in REQUIRED}, "text": body.strip("- \n")}


def load_company(folder: str) -> tuple[list[dict], list[str]]:
    docs, rejected = [], []
    for path in sorted(Path(folder).glob("*.md")):
        try:
            docs.append(parse_document(path.read_text(encoding="utf-8")))
        except ValueError as exc:
            rejected.append(f"{path.name}: {exc}")
    return docs, rejected


def allowed(doc: dict, role: str) -> bool:
    return ACCESS.get(role, 0) >= ACCESS.get(doc["access"], 2)
