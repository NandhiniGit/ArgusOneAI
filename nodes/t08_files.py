"""T08 The Archivist: company files. Guardrail: unknown access level becomes director only."""
import logging
from pathlib import Path

from core.config import settings
from core.documents import load_company
from core.models import ask
from core.schemas import Labels

LIVE = True
log = logging.getLogger(__name__)


def sample(state):
    docs, rejected = load_company(settings()["rag"]["company_dir"])
    if not docs:
        raise ValueError(f"No valid company documents ({'; '.join(rejected) or 'folder is empty'})")
    return {"docs": docs, "rejected": rejected}


def live(state):
    out = sample(state)
    notes = []
    for line in out["rejected"]:  # the file stays refused; a person reviews the suggestion
        name = line.split(":")[0]
        try:
            text = (Path(settings()["rag"]["company_dir"]) / name).read_text(encoding="utf-8")[:2000]
            labels = ask("t08", schema=Labels, filename=name, text=text)
            notes.append(f"{line} | suggested labels: {labels.model_dump()}")
        except Exception as exc:
            log.warning("no label suggestion for %s: %s", name, exc)
            notes.append(line)
    return {**out, "rejected": notes}
