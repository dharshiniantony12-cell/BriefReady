# BriefReady

BriefReady turns client requests into editable project briefs, a requirement audit, deliverables, and clarification questions. Verified source quotes are highlighted and linked to their audit cards. Conflicts and project-type gaps are surfaced for review, and client replies are processed into suggestions that require explicit acceptance.

The app does not store project data on the server. Drafts and reply history are saved in the current browser's `localStorage`. Add an LLM API key only when you want the optional model-assisted extraction; the deterministic validator remains available without it.

## Local setup

Requirements: Python 3.10 or later.

```powershell
cd "C:\path\to\BriefReady"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Optionally set `LLM_API_KEY` in `.env`. Keep this secret server-side; never add it to frontend code or commit `.env`.

Run the development server:

```powershell
python app.py
```

Open `http://127.0.0.1:5000`.

## Render deployment

1. Push the project to a GitHub repository.
2. In Render, choose **New → Web Service** and connect that repository.
3. Use **Python** as the runtime and set:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT`
4. Add optional environment variables in Render's Environment settings:
   - `LLM_API_KEY` — server-side provider key
   - `LLM_BASE_URL` — defaults to `https://api.openai.com/v1`
   - `LLM_MODEL` — defaults to `gpt-4o-mini`
   - `LLM_TIMEOUT_SECONDS` — defaults to `30`
5. Deploy. Render supplies `PORT`; the Flask development entry point reads it, while Gunicorn binds through Render's service environment.

`Procfile` declares the Gunicorn web process and binds it to Render's assigned port. No database or persistent disk is required. Because drafts are browser-local, they remain in that browser and are not shared across devices.

## Workflow

1. Paste a request or select a sample and choose **Analyze Request**.
2. Review audit cards, click verified quotes to locate their source, and resolve any conflict alerts.
3. Edit the brief, checklist, and client questions as needed.
4. In **Client Reply Loop**, paste a response and process it. BriefReady extracts explicit updates such as dates, budgets, design preferences, and content ownership. Accept or reject each proposal; accepted updates become confirmed and their reply quotes remain attached as evidence. Replies without a specific verifiable update are labeled **No proposals** and leave the brief unchanged.

The audit checks the original request for explicit dates or durations, currency amounts (including rupees), named pages, responsive targets, and content ownership before adding a requirement as Missing. Confirmed facts remain linked to their source quote.

## Tests

Run the focused Python regression suite from the project directory:

```powershell
python -m unittest discover -s tests -v
```
