"""T09: which chunk size finds DOC-5 for 'how much stock do we have'? Needs an API key.
python -m scripts.compare_chunks"""
from dotenv import load_dotenv

from core import rag
from core.config import ROOT, settings
from core.documents import load_company

load_dotenv(ROOT / ".env")
docs, _ = load_company(settings()["rag"]["company_dir"])
for size in (300, 800):
    hits = rag.search(rag.build(docs, chunk_size=size), "how much stock do we have", lambda c: True, 3)
    print(f"chunk_size={size}:", ", ".join(f"{c['id']} ({score:.2f})" for score, c in hits))
