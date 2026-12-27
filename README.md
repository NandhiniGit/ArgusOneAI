# ArgusOneAI

A single AI agent, built with LangGraph, that answers a business question such as
"new semiconductor export restrictions involving China: what happened, does it affect us,
and what should we do?" It reads public news and company files, checks the evidence,
scores the risk, writes a sourced report and asks a person to approve the actions.

The design follows `docs/ArgusAIAgent-Latest.drawio` and the AI AMC 11.0 ARGUS assignment.

## 1. Prerequisites

| Tool | Notes |
|---|---|
| Python 3.11, 3.12 or 3.13 | On Windows, tick "Add Python to PATH" when installing |
| VS Code | Install the **Python** and **Python Debugger** extensions |
| Git | Needed only to push to GitHub |
| OpenAI API key | Needed only for live mode |

## 2. Build (set up) the project

Python does not need compiling. "Building" means creating a virtual environment,
installing the packages and checking that the code loads.

Open the `ArgusOneAI` folder in VS Code, open a terminal (Ctrl+`) and run:

**Windows PowerShell**
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```
If activation is blocked, run this once in the same terminal and retry:
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Then in VS Code: Ctrl+Shift+P > **Python: Select Interpreter** > choose `.venv`.

**Check the build**
```bash
python -m compileall -q core nodes app.py run.py
python -m pytest -q
```
The tests need no API key and no network. After installing the requirements, no test should be
skipped: `tests/test_libraries.py` checks the real LangGraph and FAISS wiring.

## 3. Run

**Step 1, offline demo** (sample data, no key). Use it first to confirm the install:
```bash
python run.py --offline
```
Type `approve` or anything else when asked.

**Step 2, live mode.** Put your key in `.env` (`OPENAI_API_KEY=...`), then:
```bash
python run.py
python run.py --role director "Do new export rules affect our suppliers?"
streamlit run app.py
python run.py --attack                       # attack round
python run.py --replay logs/recordings/<file>.json
```

Every step is reported as `live`, `sample` or `fallback`. A result containing sample or fallback answers
is marked with a warning.

In VS Code you can also press **F5** and pick *offline demo*, *live CLI* or *web UI*.

The first live run is slower: `uvx` downloads the four public MCP servers
(search, fetch, finance, time). Live runs call OpenAI and are billed to your account.

## 4. Configuration (`config.yaml`)

| Setting | Meaning | Default |
|---|---|---|
| `llm.model` | Model for most steps | `gpt-4.1-mini` |
| `llm.strong_model` | Model for conflict, risk, report and fact check | `gpt-4.1-mini` |
| `embeddings.model` | Embedding model for company files | `text-embedding-3-small` |
| `rag.company_dir` | Folder of company documents | `data/company` |
| `rag.chunk_size`, `chunk_overlap`, `top_k`, `min_score` | Retrieval tuning | 800, 120, 4, 0.20 |
| `research.max_rounds` | Extra research rounds | 2 |
| `research.recursion_limit` | Step limit of the research agent per round | 12 |
| `show.sample_fallback` | A failed step uses its sample answer. **Set `false` for production** | `true` |
| `risk.approval_min_score` | Approval needed at or above this score | 4.0 |
| `mcp.servers` | Command used to start each MCP server | `uvx ...` |

Restart the app after changing the file. The API key belongs in `.env`, never here.
Setting `MODEL_NAME` in `.env` overrides both model names.

To compare chunk sizes (T09, needs a key): `python -m scripts.compare_chunks`

### Adding company documents
Add a `.md` file to `data/company/`, copying the header of an existing one (the labels,
then a `---` line). Access levels are `viewer`, `analyst` and `director`.
The documents shipped here are **fictional samples**. Replace them with your own.

## 5. Folder structure

```
ArgusOneAI/
  config.yaml          settings
  run.py, app.py       command line and Streamlit screen (T23)
  core/                graph.py, state.py, models.py, tools.py (MCP), rag.py, documents.py, crew.py, agent.py
  nodes/               one file per part, t04 to t22, each with LIVE, sample() and live()
  prompts/             house rules plus v1 and v2 for every part (the newest is used)
  data/company/        fictional company files
  data/attack/         attack round articles
  data/samples/        sample search results
  scripts/             compare_chunks.py (T09 chunk size experiment)
  tests/               automated tests
  docs/                diagram, show script, review questions
  .github/             pull request template and test workflow
  .vscode/             run and debug profiles
```

## 6. Squads, parts and code

| Squad | Parts | Code |
|---|---|---|
| Command | T01 graph, state, evidence gate; T02 tests, secrets, pull requests; T03 lights board, show | `core/graph.py`, `core/state.py`; `tests/`, `.github/`; `core/crew.py`, `docs/SHOW_SCRIPT.md` |
| Scouts | T04 Newshound, T05 Speed Reader, T06 Badge Checker, T07 Ticker Watcher | `nodes/t04`-`t07` |
| Librarians | T08 Archivist, T09 Indexer, T10 Truth Fetcher, T11 Link Finder | `nodes/t08`-`t11` |
| Detectives | T12 Mastermind, T13 Claim Hunter, T14 Lie Detector, T15 Digger | `nodes/t12`-`t15` |
| Bouncers | T16 Shield, T17 Doorkeeper, T18 Big Red Button, T19 Fact Cop | `nodes/t16`-`t19` |
| Showrunners | T20 Risk Dial, T21 Storyteller, T22 Narrator, T23 Stage Designer | `nodes/t20`-`t22`, `app.py` |

**Where the code differs from the diagram or assignment**
- Order is T11, T20, T21 (report), T19 (fact check), T18 (approval), T22, as in the assignment's map.
  The diagram places the checks before the report.
- T15 uses LangChain `create_agent`, with tools from `core/tools.load_tools` that wrap the MCP client and
  only let the agent fetch URLs returned by search.
- T10 compares similarity after `FAISS.load_local`; the index folder must only contain files this app wrote.
- There is no Teams/SharePoint connector. Point `rag.company_dir` at a locally synced folder.

## 7. Push to GitHub

Create an **empty** repository named `ArgusOneAI` on github.com (no README), then:
```bash
git init
git add .
git status                 # .env must NOT be listed
git commit -m "ArgusOneAI: initial version"
git branch -M main
git remote add origin https://github.com/vivekanandsh/ArgusOneAI.git
git push -u origin main
```
- `remote origin already exists`: use `git remote set-url origin <url>` instead of `add`.
- `Repository not found`: the repository does not exist yet, or Git is signed in to another
  GitHub account (Windows: remove the `github.com` entry in Credential Manager and push again).

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError` | Activate `.venv`, run `pip install -r requirements.txt`, re-select the interpreter |
| OpenAI `401` | Key in `.env` is wrong or revoked. An `OPENAI_API_KEY` already set in the system overrides `.env` |
| Steps listed under "Failed steps" | Open `logs/argus.log` |
| `uvx` not found | Activate `.venv` (it installs `uv`), then restart VS Code from that terminal |
| MCP timeout on first run | Run again, or raise `mcp.timeout_seconds` |

## 9. Limits before real production use

- The role selector is **not authentication**. Add single sign-on and take the role from it.
- Approval state and conversation memory are held in memory and are lost on restart.
- Company text is sent to OpenAI. Confirm that is allowed for your data.
- Public search queries are built by the model. Review them if confidentiality matters.
- The prompt-injection and private-data filters reduce risk but cannot catch everything.
- Offline mode returns sample results and does no real analysis.
- With `show.sample_fallback: true`, a failed live step can put fictional sample text into a result.
  It is labelled, but turn it off for real decisions.
- `langchain-community` (used for FAISS) is being wound down by LangChain. Plan a replacement.
