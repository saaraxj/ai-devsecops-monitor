# Implementation plan

## Repository inspection

Starting commit: `07400ef`. The repository contains the build specification, a
two-line README, and a Python .gitignore. No application, tests, or CI exists.

## Review milestone (this change)

Implement specification M1 and M2, together with the live React dashboard
explicitly requested in the kickoff. Use Python 3.12, FastAPI, SQLAlchemy/SQLite,
psutil, WebSockets, React/TypeScript, Vite, Tailwind, Recharts, Axios, and Lucide.

1. Create the complete specified directory layout; reserve future modules without
   claiming that analytics, agent investigations, approvals, or reports work.
2. Implement health/process discovery and durable session/metric APIs. Prime CPU
   sampling, verify creation time on every sample, handle access denial/exits,
   make Start/Stop idempotent, and stop active sessions during graceful shutdown.
3. Stream persisted real samples to an accessible dashboard with process search,
   configurable interval, status, elapsed time, CPU/RSS/thread charts, and history.
4. Add lifecycle, persistence, WebSocket, real-process and UI tests, lint/build
   checks, CI, and Windows PowerShell setup and smoke-test instructions.
5. Run all available checks, record evidence/limitations, and make a coherent local
   commit for review. Do not claim a remote push without a successful push.

## Assumptions and boundaries

- Monitoring measures the backend host and its visible processes. Cloud execution
  cannot measure the user's Windows machine; run both services locally for that.
- A single backend worker owns sampling tasks. SQLite tables initialize at startup;
  schema migrations are deferred until the schema changes in a later milestone.
- Only CPU/RSS/threads/status are measured in this milestone. No synthetic samples,
  network attribution, HTTP probes, AI diagnoses, or PDF/report promises.
- Start accepts process creation time from the selector to reject stale PIDs.
  One active session per process identity is reused on repeated Start requests.
- Local-only defaults and explicit browser-origin checks protect the development
  API. Remote hosting/authentication is outside this milestone.
- Future dependencies are introduced when their functionality is implemented;
  Gemini keys stay backend-only and are unnecessary for monitoring.

## Later review gates

- M3 remainder: richer session/report/approval navigation when those APIs exist.
- M4: deterministic anomalies, aggregate analytics, bounded scenario sample app,
  and small labeled real-measurement fixtures.
- M5: bounded LangGraph/Gemini tools, audit trail, security scans, human approvals.
- M6: factual PDF reports, optional Isolation Forest/probes, end-to-end demo.

Stop for review after this milestone; do not implement the later gates yet.
