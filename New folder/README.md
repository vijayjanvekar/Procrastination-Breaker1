# Procrastination Breaker AI

A personal productivity workspace built with React, Vite, FastAPI and Gemini. Start with a real task, plan the next step with the coach, and use a focus session to get going. New accounts start empty.

## Run on GitHub Codespaces

Set the Codespaces secret GEMINI_API_KEY for this repository. From its root run `bash run-codespace.sh`. Open port 8000 from the Ports panel. SQLite records persist in the codespace until deletion.

## Run in VS Code on Windows

Install Python 3.12 with the Windows Python launcher, Node.js 22.12+ or 24 LTS, and VS Code. Extract the ZIP first. In VS Code choose **File → Open Folder** and open **Procrastination-Breaker-AI**, the folder containing this README, `backend` and `frontend`.

**1. Start the API.** Open Terminal → New Terminal, use PowerShell, and run these from the project root.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `backend/.env` in VS Code. Paste your Google AI Studio key after `GEMINI_API_KEY=`. Set `GEMINI_MODEL` to a text model available to that key if your project uses a different model. Save the file. [Get a Gemini API key](https://aistudio.google.com/apikey) · [Model directory](https://ai.google.dev/gemini-api/docs/models)

```powershell
.\.venv\Scripts\python.exe db.py
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
```

Keep this terminal open. Visit http://localhost:8000/api/health for the status or http://localhost:8000/docs for the interactive API. SQLite creates `backend/productivity.sqlite3`. Database initialization is idempotent and also runs at server startup.

**2. Start React.** Open a second PowerShell terminal at the project root.

```powershell
cd frontend
Copy-Item .env.example .env
npm.cmd ci
npm.cmd run dev -- --port 5173 --strictPort
```

Open http://localhost:5173. Choose **Create your workspace**, register, then add your first task. The two servers must stay running. These commands use the virtual environment directly and also work when PowerShell script activation is restricted.

## Try a complete workflow

1. Add “Prepare my Computer Networks presentation” under Tasks. Choose a deadline and priority.
2. Open AI Coach → Task breakdown. Enter “I have 45 minutes today to prepare a five-slide presentation about CSMA/CA.” Inspect the ordered steps, estimates and suggested schedule. **Add these steps to Tasks** saves the plan in one transaction.
3. In Conversation, describe what you are avoiding. The coach sees the latest 12 chat messages, up to 12 pending tasks, your time zone, date and daily goals. Conversation shows the latest 100 messages. Submitted messages and this context go to Google. Conversation turns are saved after successful replies.
4. Start a focus session. Default lengths are 25 minutes for focus and 5 for breaks. Choose 1–180 minutes, pause, resume, or reset. Closing or refreshing the tab preserves the deadline. An expired focus session is recorded on the next workspace or timer request, even after a server restart. Resetting early discards the unfinished session. Breaks are excluded from focus totals.
5. Mark a task complete. Overview and Analytics show your real activity. Settings changes your display name, time zone and light/dark appearance.

## How progress is calculated

- The daily score is 50 × the fraction of the task goal reached plus 50 × the fraction of the focus-minute goal reached. Each fraction is capped at 1. Default daily goals are 3 tasks and 50 minutes. Changing today's goals updates today's score.
- The weekly graph shows seven local calendar days. Each completion is recorded using the profile time zone. Changing your time zone affects new records. Undoing a task completion reverses its contribution to the original day. Deleting a completed task keeps its historical activity.
- The completion ring uses your currently saved tasks. A streak counts consecutive days with a recorded task completion or completed focus session. Yesterday's streak stays active until the end of today.

## Deploy publicly with GitHub, Neon, Render and Vercel

The included configuration targets free hosting plans. Select the plan offered by each provider for your account. Gemini access and quotas depend on the model and Google project. Hosting accounts, repository creation and API credentials are supplied by the project owner.

1. **GitHub.** Create an empty repository. From the extracted project root run the commands below. Replace the example remote with your own URL. The included .gitignore excludes .env files, SQLite data, virtual environments and node_modules.

   ```powershell
   git init
   git add .
   git commit -m "Add Procrastination Breaker AI"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
   git push -u origin main
   ```

2. **Neon.** Create a PostgreSQL project and copy its connection string from Connect, including the TLS options. Use it as the backend `DATABASE_URL`. Use persistent PostgreSQL for public hosting because Render's free service filesystem is ephemeral. [Neon connections](https://neon.com/docs/connect/connect-from-any-app)
3. **Render.** Select New → Blueprint and connect the GitHub repository. The root `render.yaml` configures Python, the build command, startup, health checks and the free instance. Enter `DATABASE_URL` and `GEMINI_API_KEY` as secrets. Set `FRONTEND_ORIGINS` temporarily to `http://localhost:5173` if the Vercel URL is pending. Apply the blueprint. Copy the actual HTTPS service URL and visit its `/api/health` endpoint. [Render Blueprints](https://render.com/docs/infrastructure-as-code)
4. **Vercel.** Import the same repository. Set the root directory to `frontend`, select Vite, use Node 22.12+ or 24, and set `VITE_API_URL` to the Render HTTPS service origin with **no trailing slash and no /api suffix**. Deploy. `frontend/vercel.json` defines the install, build and output settings. [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite)
5. **Connect the deployed services.** Copy the actual Vercel origin (for example `https://your-app.vercel.app`) into Render's `FRONTEND_ORIGINS` and restart/redeploy the service. Multiple allowed origins are comma-separated. Rebuild the frontend after changing any VITE variable. Open the public Vercel site, register, create a task, refresh, and send a coach message. The first backend request after inactivity may take longer. [Render free services](https://render.com/docs/free)

## Configuration and source map

| File | Purpose |
| --- | --- |
| frontend/src/main.jsx | Landing, auth, navigation, dashboard and analytics |
| frontend/src/tools.jsx | Task manager, AI chat and breakdown, focus timer, settings |
| frontend/src/api.js | Authenticated API requests, session expiry and error feedback |
| frontend/src/style.css | Responsive layout and light/dark themes |
| backend/main.py | REST routes, auth, timer transitions, goals and statistics |
| backend/coach.py | Server-side Gemini REST integration and validated plans |
| backend/db.py and schema.sql | SQLite/PostgreSQL adapters and initialization |
| backend/tests/test_app.py | Repeatable API integration tests |

Passwords use salted scrypt. Session tokens are random, live for seven days, are hashed in the database, and are revoked on logout. The browser keeps the token in session storage. User-specific queries check ownership. Login, registration and AI endpoints have database-backed rate limits. Gemini credentials belong only in backend environment variables. Tasks, timer and analytics work independently of the AI provider.

## Verify and troubleshoot

From `backend`, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. By default tests create a temporary SQLite database and simulate Gemini responses. To test PostgreSQL, set `PB_TEST_DATABASE_URL` to a dedicated, empty test database. The suite writes test accounts there. From `frontend`, run `npm.cmd run build` for a production build.

| Symptom | Check |
| --- | --- |
| npm reports missing package.json | Open the extracted project folder, then change into frontend before running npm. |
| Could not reach the server | Open /api/health, verify VITE_API_URL, check the exact browser origin in FRONTEND_ORIGINS, and restart the affected service. |
| Chat reports setup incomplete | Put the key in backend/.env locally or in Render environment variables, then restart the API. |
| Gemini rejects configuration or reports quota | Check the model ID, project access, and quota in AI Studio. Your draft remains in the chat box. |
| Data disappears after hosting restart | Set DATABASE_URL to your persistent Neon PostgreSQL connection string. |

