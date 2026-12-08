# TriAgent

A multi-agent workflow that triages GitHub issues, investigates the cause, drafts a fix and, after human approval, opens a draft pull request.

## Flow

fetch → triage → investigate → fix → review → **human approval** → draft PR

| Part | File | Job |
|---|---|---|
| Fetcher | `fetcher.py` | Gets open issues and recent commits, clones the repo |
| Triage agent | `triage.py` | Sets type, priority and duplicates |
| Investigator agent | `investigator.py` | Searches and reads code to find the likely cause |
| Fixer and reviewer | `fixer.py` | Drafts a diff and critiques it (2 attempts at most) |
| Approval and traces | `app.py` | Streamlit trace viewer and approve/reject screen |
| PR step | `pr.py` | Opens a draft PR only for an approved patch |
| Pipeline | `run.py` | Runs fetch to fix with one shared budget and trace |

## Guardrails

| Guardrail | How it works |
|---|---|
| Call budget | `run.py` allows 25 agent and tool calls per run (fetching is not counted) |
| Loop detection | A third identical call stops the run |
| Limited tools | The investigator can only search, read and view history |
| Patch checks | Edits must match once, only in investigated files; Python syntax is checked |
| Human approval | The approval is tied to a hash of the repo and patch |
| Own repos only | For other owners, only a local comment draft is saved |
| Prompt injection | Agents are told to treat issue and file text as untrusted (this reduces risk, it does not remove it) |

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `.env` (never commit it):

```
GEMINI_API_KEY=...
GEMINI_MODEL=gemini-3.8-flash
GITHUB_TOKEN=read_only_token
GITHUB_WRITE_TOKEN=token_with_contents_and_pull_requests_write
```

## Usage

```powershell
python run.py https://github.com/owner/repo
python -m streamlit run app.py
python pr.py
```

Use public repos only: issue text and code are sent to Gemini, and free-tier content may be used by Google.

## Failure demos

- `python demo_guardrails.py` shows the loop and budget stops.
- Set `max_calls=3` in `run.py` to stop a real run.
- Edit `summary` in `runs/fix.json` after approving: `pr.py` blocks it.


## Limitations

- No tests are run. Reviewer approval is only a second LLM opinion.
- Handles one issue per run, and at most 10 fetched issues.
- The fixer edits at most 3 existing files and cannot create new ones.
- An existing local clone is not updated automatically.
- `pr.py` cannot resume after a partial failure; delete the leftover branch by hand.
- Approval and PR steps are logged in separate trace files.