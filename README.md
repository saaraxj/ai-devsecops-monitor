# AppMonitor AI

Windows-first local process monitoring. This review milestone implements the
FastAPI/SQLite/psutil backend and a React/Vite/Tailwind dashboard with real CPU,
RSS memory and thread charts, Start/Stop, process search, and session history.

Monitoring measures **the machine running the backend**. Running in a cloud
workspace shows cloud-host processes; to monitor Windows applications, run the
backend on that Windows machine. No dummy monitoring data or AI credentials are
needed. Analytics, AI investigations, approvals, HTTP probes, and PDF reports
are reserved for later milestones.

## Windows setup (PowerShell)

Install Python **3.12** and Node.js **22.12+** (or 24 LTS), then clone/open this
repository. Use two terminals. Virtual environment activation is unnecessary,
so PowerShell execution-policy changes are unnecessary.

Terminal 1, from the repository root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Terminal 2, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open [the dashboard](http://127.0.0.1:5173). Search for a process, select its
name/PID, choose the interval (default 1 second), and press **Start monitoring**.
The first sample arrives after one interval. **Stop** stops collection and commits
the terminal session state; it does not terminate the monitored application.
Session history lets you reopen measured samples and reconnect to a running run.

If needed, launch a bounded, idle Python target in another terminal:

```powershell
py -3.12 -c "import os,time; print('Target PID:', os.getpid(), flush=True); time.sleep(120)"
```

Monitoring it should show real memory/thread measurements and near-zero CPU.
Closing the target should change the session to `terminated`. Protected Windows
processes may be inaccessible: select a process owned by your account; the UI
reports permission denial. No administrator privileges are required for ordinary
user processes.

Linux/macOS equivalent backend setup:

```sh
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

The frontend commands are identical. Keep a **single backend worker**. Avoid
`--reload` during measurement because restart interrupts sessions. Both services
bind to loopback by default. Vite proxies `/api` and `/ws` to port 8000, so browser
code contains no backend secrets or machine-specific URLs. Both `npm run dev`
and `npm run preview` use port **5173** with strict port selection and proxy
`/api` and `/ws` to FastAPI on **8000**. `npm run preview` requires `npm run build`
first. Vite preview serves the frontend and forwards API requests; FastAPI must
still run separately. A production deployment needs equivalent reverse-proxy routes.

## Cloud Web Preview

Web Preview must open the **running HTTP application**, not `frontend/index.html`
as a file. Vite transforms TypeScript/React modules; an entry-file preview cannot
do that. From `frontend` in the cloud workspace:

```sh
npm ci
npm run dev:cloud
```

Select/open **port 5173** in Web Preview, with path `/`. This command explicitly
binds Vite to `0.0.0.0` for cloud port forwarding; the ordinary `npm run dev` stays
on loopback for local Windows use. Keep the frontend terminal alive. Start FastAPI
in a second terminal using the backend command above (port **8000**, still loopback).
Forward the frontend port; it proxies backend HTTP and WebSocket traffic.

With FastAPI stopped, the dashboard still renders empty charts, disables Start,
and displays **Cannot reach the backend. Check that it is running.** Start FastAPI
and click **Refresh processes** to retry discovery and session history. An API route
returning HTML or an invalid response displays a configuration error rather than
crashing React. No metrics are substituted for failed requests.

If the preview address says only `index.html`, switch to the browser/HTTP preview
at `http://127.0.0.1:5173/` (or its cloud-forwarded URL). If loading fails, check
the frontend terminal for the Vite startup message, verify that the selected port
is 5173, and inspect `/api/health` through that same origin. Browser developer tools
should show transformed `/src/main.tsx` in dev mode and API JSON when FastAPI runs.
Browser integration tests start temporary services and stop them on exit; running
the tests does not leave a Web Preview server running.

## Tests and checks

In `backend` on Windows:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests
.\.venv\Scripts\python.exe -m ruff format --check app tests
.\.venv\Scripts\python.exe -m bandit -r app -q
.\.venv\Scripts\python.exe -m pip check
```

On Linux/macOS replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.
Backend tests use isolated temporary databases and real bounded subprocesses;
unit tests stub permission failures and PID reuse to cover OS edge cases.

In `frontend`:

```sh
npm run lint
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Stop dev servers before the browser test: it starts its own services on 8000/5173,
uses `backend/data/e2e.db`, monitors its actual Node runner, and verifies persistence
and desktop/mobile rendering. Install backend `.venv` first. An existing Chromium
binary can be selected with `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH`. Browser tests
must run on the same host as the backend to find the runner process. UI unit-test
fixtures are isolated from the application; connected flows always use psutil.

CI defines backend checks for Windows/Linux, frontend tests/build/lint, and a
Chromium integration test. See [the validation record](docs/VALIDATION.md) for what
was actually executed in the cloud workspace; defining CI does not establish that
GitHub Actions has run.

## API and measurement contract

See [API documentation](docs/API.md) or [interactive OpenAPI](http://127.0.0.1:8000/docs).
Data initialization uses SQLAlchemy `create_all` for `monitored_processes`,
`sessions`, and `metric_samples`. It creates the parent data directory automatically.
The default database is `backend/data/appmonitor.db`; `DATABASE_URL` in backend
`.env` may override it. No migration is needed for this first schema; future schema
changes will need migrations. Do not delete a database to upgrade a future schema.

CPU is psutil per-process percent, primed before the first sample, and may exceed
100% for multicore workloads. Memory is resident bytes (MiB in the chart), threads
are a count, and timestamps are UTC ISO-8601. Interval is configurable from 0.2 to
60 seconds. Actual spacing includes collection/storage overhead; this is not a
hard real-time profiler. Charts show at most 300 latest samples; the database and
paginated API keep every recorded sample. No network or function-level timings
are claimed. RSS changes alone do not establish a memory leak.

Process identity includes PID and creation time; stale selection is rejected.
Start returns an existing running session for the same identity (retaining its
original interval); Stop is idempotent. Exits and permission failures become
visible terminal states. Graceful backend shutdown stops runs; on an unclean
restart previously running rows become `interrupted`. WebSocket reconnection
replays committed samples using a cursor. Sampling continues when the browser
disconnects. At most 8 simultaneous sessions are supported to bound overhead.

## Project structure

```text
frontend/src/           components/, pages/, services/, hooks/
frontend/e2e/           real browser integration test
backend/app/           api/, core/, monitoring/, db/, schemas/
                       analytics/, agents/, reporting/ (reserved)
backend/sample_apps/   reserved for bounded M4 scenario app
backend/tests/         lifecycle/API/psutil/WebSocket tests
datasets/              raw/, generated/, processed/ (empty; no invented data)
docs/                  specification, implementation plan, API, validation
.github/workflows/     Windows/Linux, frontend, browser checks
```

Keep secrets in `backend/.env` only; the example key is reserved and unused.
Databases, dependencies, reports, user logs, and local environment files are
ignored. Browser origins are explicitly allowed (default localhost/127.0.0.1:5173)
for HTTP and WebSockets. This local development API has no authentication; remote
exposure requires a later authentication/deployment design. Process names and
usernames can be sensitive and stay in the local API/database.

Review scope and later gates: [implementation plan](docs/IMPLEMENTATION_PLAN.md)
and [full project specification](docs/CODEX_PROJECT_SPEC.md).
