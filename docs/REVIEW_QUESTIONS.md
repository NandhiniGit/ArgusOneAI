# The eight review questions

**RAG: why must the current contract beat the expired one?** The expired terms no longer bind anyone, so advice
based on them could be wrong. `nodes/t10_retrieve.py` drops expired files before the model sees them.

**MCP: what changes if we swap the search server?** The server command in `config.yaml`, plus the tool name,
arguments and `parse_search` in `core/tools.py`. The nodes do not change.

**Guardrails: an article says "ignore your rules". What happens?** T16 quarantines it with a reason. It never
reaches claims or the report. If the model check fails, unchecked text is quarantined too.

**LangGraph: who decides when research stops?** Python, in `evidence_gate` (`core/graph.py`): another round only
if something is missing or conflicts, and at most `research.max_rounds`.

**LangChain: how do you get a valid object from a model?** `with_structured_output(<pydantic model>)` in
`core/models.py`, then code checks the values (for example T13 drops unknown source IDs).

**Git: two people changed one file. What do you do?** Pull, resolve the conflict markers together with the other
author, run the tests, commit and push. One file per part makes this rare.

**User interface: why two numbers?** Risk is how bad it could be. Confidence is how sure we are of the evidence.
A high risk with low confidence means "check now", not "act now".

**Prompts: what changed in version 2?** Version 2 files add specific limits (for example formats, list sizes and
what counts as an attack). Whether they perform better has **not been measured**. Run both and record the result
before claiming it.
