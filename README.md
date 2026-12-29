# ConnectFlow

**[Launch the interactive demo](https://ashish2223.github.io/ConnectFlow/)** · [View test results](docs/VALIDATION.md) · [Run locally](#quick-start-on-windows)

**ConnectFlow is an AI-assisted workflow tool for support teams handling delayed orders.** It brings order lookup, ticket creation, logistics alerts and customer reply drafts into one review queue.

An agent can describe a rule in plain English, such as “If a delivery is late, open a ticket and draft a reply without notifying logistics.” The optional Groq planner proposes the steps, FastAPI validates them, and the agent can edit the rule before saving it. Each matching order requires approval.

**What happens if a service times out?** In a [simulated HTTP 504 test](docs/VALIDATION.md), the help desk saved a ticket but lost the confirmation. ConnectFlow retried with the same action key and received the original ticket number. The agent could continue without opening a second ticket.

## Try the recovery demo

1. Select **Neil Das** in the run queue and open **Activity log**. The ticket was saved before the logistics service went offline.
2. Click **Retry failed step**. The workflow resumes at the alert and keeps the original ticket.
3. Open **Outbox** and find run **#4**. You should see one ticket, one alert and one reply draft.

The **browser demo** uses fictional orders and simulated services. Refresh to reset it or open `docs/index.html` offline. The **local FastAPI app** adds webhook intake, SQLite storage and optional Groq planning. Sending an alert to a real Slack channel requires separate confirmation.

## How a run works

```mermaid
flowchart TD
    A[Incoming complaint] --> B{Order matches?}
    B -->|No| C[Skip and record reason]
    B -->|Yes| D{Operator approves?}
    D -->|No| E[Decline]
    D -->|Yes| F[Execute selected sandbox actions]
    F -->|Transient failure| G[Retry with the same action key]
    G -->|Retries exhausted| H[Pause for manual recovery]
    H -->|Resume| F
    G -->|Success| I[Save receipts]
    F -->|Success| I
    I --> J{Alert present and export confirmed?}
    J -->|Yes| K[Post to Slack]
    J -->|No| L[Keep local]
```

Planning is separate from execution. Groq can convert an instruction into a constrained proposal. The operator reviews and saves the workflow, approves matching runs, and separately confirms any Slack post.

See [field test notes](docs/VALIDATION.md) for observed results, including a dropped acknowledgement and a real Slack channel post.

## Quick start on Windows

1. Extract the whole ZIP to a writable folder, such as Documents. Do not run from inside the archive.
2. Use Python 3.11 or 3.12 with pip. Python 3.12 is recommended. If needed, install it from [python.org](https://www.python.org/downloads/windows/) and enable the Python launcher.
3. Double-click **start.bat**. It creates a private environment in the project folder, downloads the dependencies on the first run and opens the local console.
4. Keep the terminal window open. If the tab does not open, visit [127.0.0.1 on port 8765](http://127.0.0.1:8765). Stop the server with Ctrl+C.

Use a modern browser. No database server, Docker, Node, external account or API key is needed to run the app. For a demo without Python, open the standalone HTML edition in a browser with JavaScript enabled. Refreshing that edition resets all changes.

### Manual startup

Run these commands from this folder. On Windows use `.venv\Scripts\python.exe` in place of `.venv/bin/python` and `py -3.12` in place of `python3`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-cache-dir -r requirements.txt
.venv/bin/python run.py
```

If port 8765 is busy, append `--port 8766` to the last command. If a previous setup used an incompatible Python version, rename the project's .venv folder and rerun setup. The data folder is separate. Move data to a backup location while the server is stopped to start a fresh sandbox. Do not restore just one of the two databases.

## Three demonstrations

| Scenario | Steps | Evidence |
|---|---|---|
| Build a workflow | Workflows → Build workflow. Enter “For delayed orders create a ticket and draft a reply”. Generate a proposal, review the checkboxes, name it and save. Start a run for CF-1042 and approve. | Exactly two receipts. No logistics alert. |
| Skip a non-match | New run → Delivery recovery → CF-1043. | The order is in transit. No actions run. |
| Lose a confirmation | New run → Delivery recovery → CF-1042 → Lost confirmation. Approve and open Activity log. | The sandbox saves the first ticket and simulates HTTP 504. A retry returns the original receipt. |

All customers, dates and orders are fictional fixtures. The initial seven runs include examples of each major state. The dashboard summarizes the latest 200 runs and the outbox shows up to 600 recent receipts. Use the refresh icon to pick up new webhook events.

## Integrate a local client

In a second PowerShell window, while the server is running, execute the following command twice. The same run number should come back both times. Edit the message while keeping the same event ID to see HTTP 409. A different complaint requires a new event ID.

```powershell
$body = @{event_id='demo-200';order_id='CF-1042';message='My package is late';workflow_id=1} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8765/api/v1/runs' -ContentType 'application/json' -Body $body
```

| Route | Purpose |
|---|---|
| GET /health | Startup check |
| GET /openapi.json | Machine-readable schema |
| GET /api/v1/state | Runs, workflows, sample orders, sandbox receipts and configuration flags |
| POST /api/v1/preview | Convert a prompt into a proposed condition and action list |
| POST /api/v1/workflows | Save a validated workflow |
| POST /api/v1/runs | Ingest an event for order lookup and review |
| GET /api/v1/runs/{id} | Fetch one journal and its receipts |
| POST /api/v1/runs/{id}/{action} | Send an empty JSON object to approve, decline or retry |
| POST /api/v1/slack/{id} | Optional live export with explicit confirmation |

## What is real and what is simulated

- FastAPI, HTTP webhook intake, input validation, SQLite persistence, the approval queue and retry logic run locally. The browser has no third-party dependencies.
- The order, ticket, logistics and draft services use a second FastAPI app through HTTPX's in-process ASGI transport and a separate SQLite database. These are simulated systems. No customer email is sent.
- Without a key the planner uses keyword rules. It recognizes delayed versus all orders and three fixed actions in ticket, alert, draft order. It cannot interpret arbitrary exceptions, schedules or nested conditions. Review every proposal. Steps are constrained by Pydantic, even when the model is enabled.
- The optional standalone HTML demo uses in-memory JavaScript and the same synthetic examples. It has no Python server, network integrations, persistent database or live AI calls.

## Optional live connections

**Windows** — Use `start-connected.bat` instead of `start.bat`. On other systems use `python run.py --connected` in your virtual environment. Enter the Slack webhook first and the Groq key second at the hidden prompts. Press Enter to skip either service. Open [the local console](http://127.0.0.1:8765) manually. Stop the server before switching modes.

- **Groq** receives the workflow instruction and fixed planning rules only when generating a proposal. The model is `openai/gpt-oss-20b`. The response must pass JSON schema and application validation. Check every proposal for intended meaning. A failed Groq call shows an error and clears the selected actions. The planner limits requests to eight per minute per server process.
- **Slack** requires a completed run with a logistics alert. Use a dedicated test channel and confirm the intended destination in Slack before exporting. Start with the seeded **Logistics alert** run. The optional connections use the same local app and database as the default launcher.

### Alternative configuration for the standard launcher

Leave both disabled for practice. Set variables only in a private environment before starting the server. Do not paste credentials into the UI, commit them to Git or include them in screenshots. The app does not read .env files. The connected launcher uses only the hidden prompt values for these integrations.

- **AI planner** uses `CONNECTFLOW_OPENAI_API_KEY` and optional `OPENAI_MODEL` (default `gpt-4o-mini`). Generating a proposal sends the workflow instruction to OpenAI Chat Completions. Provider charges may apply. Only use synthetic prompts. On network errors or invalid output, the app attempts local parsing and labels the fallback.
- **Slack export** uses `CONNECTFLOW_SLACK_URL` for a Slack incoming webhook. Select a completed run with an alert, click **Export to Slack**, review the text and confirm. This sends a real message to the webhook's configured destination. Routine approvals do not export anything. An unconfirmed response requires manual inspection in Slack. A reservation prevents a blind second send.

## Design decisions

The browser calls FastAPI. The engine stores a snapshot of the chosen workflow alongside each event. SQLite serializes transitions with BEGIN IMMEDIATE. A second approval sees an already completed run and receives HTTP 409. A unique inbound event ID handles repeated deliveries. An independent unique pair of run ID and action type protects the sandbox from duplicated writes, including retries after a lost acknowledgement.

A failed workflow retains receipts for earlier actions. Retry skips those actions. The outage simulator clears on manual retry. Each failed transient operation has two automatic retries with short demo delays. If the app stops after a sandbox write but before the workflow transaction commits, re-approving the same run reuses its sandbox receipt. That guarantee depends on cooperation from the receiving service.

This design targets one trusted operator on one computer. It has no user authentication, worker queue, tenant separation or public webhook verification. Local processes can call the API. Use synthetic data, keep loopback binding and avoid public tunnels. Real deployment would need authenticated operators, signed incoming events, rate limits, durable background jobs, per-tenant credentials, observability and reconciliation of uncertain external side effects.

## Developer checks

Use the virtual environment Python. Tests run with temporary stores. The JavaScript and browser checks change the running sandbox, so use a fresh copy with optional integrations off.

```sh
python -m unittest discover -s tests -v
python build_demo.py docs/index.html
```

The optional CI workflow runs Python tests and measures coverage. The Node 22 renderer check uses a small document adapter and a running server. The optional Playwright check opens real browser windows in headless mode at desktop and mobile widths. Neither tool is a runtime requirement.

```sh
node tests/ui.mjs
python -m pip install playwright
python -m playwright install chromium
python tests/browser_test.py
```

See the [demonstration and pilot plan](docs/INTERVIEW.md) for a two-minute walkthrough.
