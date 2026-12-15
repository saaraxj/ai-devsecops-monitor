# M9 — Security audit and manual remediation

M9 adds a DevSecOps workspace without redesigning the existing eight pages or
changing the monitoring, ML, investigation, personalization or report workflows.
There are no new production Python/JavaScript dependencies. The existing SQLite
database gains an additive `security_audits` table; back up the database before
local acceptance. README/release publication changes are deferred.

For the subsequent Windows scanner fixes, exact PowerShell verification commands,
current validation and limitations, see [Scanner integration fixes](M9_SCANNER_INTEGRATION_FIXES.md).

## Implementation

- **Authorization:** reuse `AGENT_SCAN_ROOTS` aliases. Empty configuration denies
  all projects. Each audit/re-scan requires explicit consent. APIs accept aliases,
  never arbitrary directories, commands, executable overrides or remediation edits.
  Re-scans must reference a finished audit of the same alias and configured root.
- **Execution:** the existing scanner process runner reads private snapshots with
  fixed argument arrays, private HOME/cache/config, output/time limits and owned
  process-tree cleanup. No shell, project scripts, package installation, resolution,
  automatic fixes or automatic PR creation. Symlinks/junctions and boundary escapes
  are rejected/excluded; partial coverage prevents a pass. Only one audit runs at once.
- **Scanners:** pip-audit for flat pinned Python inventories; npm audit for npm v2/v3
  lockfiles; existing Bandit adapter and local Semgrep rules for Python eval,
  `subprocess(..., shell=True)` and JavaScript/TypeScript eval. Bandit uses its
  installed rule set and does not trust project `nosec` suppressions. Semgrep
  registry downloads and project-provided scanner rules/config are not used.
- **Evidence:** scanner/advisory IDs, aliases, package, installed version, reported
  fix targets, severity, published numeric CVSS/vector, file and line when supplied.
  Missing CVSS stays unavailable (published zero remains zero); no scores are
  generated. Scanner severity labels are not CVSS. Unsupported or invalid output,
  missing tools, timeouts and skipped files never become successful clean scans.
- **Agent:** one bounded LangGraph workflow reuses the existing Gemini provider:
  select applicable scanner order → execute → review. The executor completes all
  applicable coverage even if AI omits a scanner. AI cannot introduce tools,
  paths or shell commands. Review is opt-in, redacted, evidence-bounded and cites
  finding IDs; unsupported citations/numeric scores/upgrade claims are withheld.
  Treat all remaining AI prose as suggestions requiring human review. Missing
  keys, quota failures and malformed responses leave deterministic scanning,
  manual advice and policy available. No live Gemini calls were made in validation.
- **Persistence/UI:** durable history, scanner progress/availability, filters,
  six severity counts, findings, manual/optional AI advice, re-scan comparison,
  gate, loading/error states and dark/light responsive layouts. Interrupted work
  recovers as incomplete. “Not observed” compares completed scanner evidence; it
  does not certify that every defect is fixed or that a later scan is clean.

Main code: `backend/app/security/`, `backend/app/api/security_routes.py`,
`backend/scripts/security_gate.py`, `frontend/src/pages/DevSecOpsDashboard.tsx`.
Endpoints: `GET /api/security/status`, `POST /api/security/audits`,
`GET /api/security/audits?offset=0&limit=25`, `GET /api/security/audits/{id}`.

This retains the existing **local single-operator trust model**, not multi-user
authentication. Keep the server on loopback; do not expose it publicly. Dependency
names/versions are sent to PyPI/npm advisory services after consent. AI consent
separately permits redacted findings to reach the configured Gemini model and
consume provider quota. No 21st.dev fetches or paid design tools are involved.

## Configuration and supported scope

Keep the existing installation/startup workflow. For a source checkout, add to
`backend/.env` using **your own absolute path**, then restart the backend:

```dotenv
AGENT_SCAN_ROOTS={"project":"C:/Projects/my-authorized-project"}
SECURITY_GATE_THRESHOLD=high
SECURITY_PIP_AUDIT_EXECUTABLE=
AGENT_SEMGREP_EXECUTABLE=
```

On Linux/macOS use your project's absolute POSIX path. Optional executable values
must point to trusted installed tools; otherwise PATH discovery is used. Existing
`AGENT_TOOL_TIMEOUT_SECONDS` (20 default) and `AGENT_TIMEOUT_SECONDS` (150 scanner
budget default) apply. AI has separate existing bounded request timeouts.

Full coverage requires operator-provisioned pip-audit, npm, Bandit and Semgrep.
The application never provisions them. For developers who want these optional
tools, from the repository root, using their existing backend virtual environment:

```sh
backend/.venv/bin/python -m pip install -r backend/requirements-security.txt
python3.12 -m venv .semgrep-venv
.semgrep-venv/bin/python -m pip install semgrep
```

On Windows use the corresponding `Scripts/python.exe`/`Scripts/pip-audit.exe`
paths. Bandit is in existing development requirements; npm ships with Node.
Use a compatible trusted Semgrep executable if available for your platform;
an unavailable/incompatible tool produces incomplete coverage. Keeping Semgrep
isolated avoids conflicts with application dependencies. These are optional
operator setup commands, not new end-user startup steps. Internet access to
`pypi.org` and `registry.npmjs.org` is needed for current dependency advisories;
standard proxy/CA environment settings are forwarded only to dependency scanners.
Gemini/cloud SDK secrets and arbitrary project environment settings are excluded.

Supported inventories are flat `name==version` requirements files in UTF-8 or
BOM-marked UTF-16 (PowerShell exports are normalized privately to UTF-8). Prefer
`requirements*.lock` in each directory, or npm lockfiles version 2/3 with matching
`package.json`. Python includes, ranges, URLs, markers, editable installs, poetry/uv
resolution, npm workspaces/links and missing locks are incomplete, never resolved
or installed. Every Python manifest directory needs a supported inventory.
For an existing resolved environment, an operator can create a **separate** pinned
inventory with that environment's `python -m pip freeze`; review it and place an
appropriately named lock in the authorized project. Do not overwrite source
requirements to satisfy this audit. A pinned inventory only covers what it lists.

Bounds: 512 copied supported files/manifests, 8 MiB snapshot, 64 KiB per source
file, 2 MiB per dependency manifest, 1,000 directories, four inventories per
dependency scanner, 1,000 Python pins. Existing SAST snapshot limits are 128 files/
1 MiB; scanner output is bounded to 2 MiB, source findings to 100 per adapter and
combined stored findings to 500. Exclusions/truncation are reported incomplete.
Nested tests/fixtures, `*.test.*`/`*.spec.*`, generated/dependency/credential
directories and virtual environments are outside the normal production scope;
declared exclusions are shown separately from incomplete coverage. An explicitly
selected fixture root is still scanned. No scanner is waived because of exclusions.
This is a lightweight advisory/pattern audit, not full SAST, secrets detection,
dependency resolution, exploitability analysis or a proof of security.

### Windows executable

Existing packaging/build/startup commands and runtime requirements are retained;
no packaging constraints or release automation changed. PyInstaller's existing
`collect_submodules("app")` includes M9, local Semgrep rules remain bundled, and
Bandit continues using the bundled `--bandit-worker`. npm on Windows uses
`node.exe` plus npm's JavaScript CLI, never a `.cmd` shell command. External
pip-audit/npm/Semgrep are optional and honestly reported unavailable when absent;
the standalone executable does **not** newly bundle them or require them for
existing monitoring features.

For packaged runs, configure non-secret `scan_roots`, `security_threshold`,
`security_pip_audit_executable` and `semgrep_executable` in the existing user
`settings.json`, then restart. Example value: `"scan_roots": {"project":
"C:/Projects/my-authorized-project"}`. Gemini credentials remain in the existing
native DPAPI flow. Idle key rotation also updates the security service; active
investigations/audits defer the change to restart. History stays in the existing
user database, not beside the executable or in its extraction directory.

## Shared CI gate

`backend/app/security/policy.py` is authoritative for both dashboard and CI:

| Result | Meaning | CLI exit |
| --- | --- | --- |
| passed | All applicable supported coverage completed, no unknown severity and no threshold breach | 0 |
| failed | At least one known finding at/above the threshold, even if other coverage is incomplete | 1 |
| incomplete | Missing/error/partial coverage, unknown severity, invalid inventory or no supported targets, with no known breach | 2 |

Default threshold **high** includes High and Critical. Choices: low, medium, high,
critical. Set repository Actions variable `SECURITY_GATE_THRESHOLD` or pass CLI
`--threshold`; invalid environment configuration fails closed. Audit completion
and gate outcome are separate: a scanner run can finish with an incomplete gate.

The existing `final-security` job now uses this policy for backend resolved CI
inventory and frontend lockfile, with a 12-minute job bound. No new job/matrix or
Gemini dependency. It retains the real Semgrep adapter smoke check and uploads
JSON results. Existing Linux/Windows backend and Windows packaging checks remain.
Both failed and incomplete gate exits fail the check; artifacts explain why.

Manual CLI example, **from backend**, against a directory you own:

```sh
.venv/bin/python -m scripts.security_gate --project /absolute/authorized/project --authorized --threshold high --output data/my-audit.json
```

Windows: replace interpreter with `.venv\Scripts\python.exe`. `--python-lock`
explicitly authorizes a separate flat resolved CI inventory, with no resolution;
the artifact labels that inventory separately. `--output` creates a new file and
refuses to overwrite existing files. CLI output is JSON and never calls Gemini.

## Validation performed

Validation on Linux, Python 3.12, Chromium, against base main `ca1b368`:

| Check | Actual result |
| --- | --- |
| Final backend regression suite | 359 passed, 1 Windows-only DPAPI test skipped |
| M9 + desktop focused tests after key-rotation integration | 57 passed, 1 Windows-only DPAPI test skipped |
| Frontend unit tests | 99 passed across 17 files |
| Existing browser / agent / integration workflows | 19 / 2 / 2 passed |
| New real-Bandit security browser workflow | 2 passed; failed → manual fixture edit → incomplete re-scan, persistence, authorization/injection rejection |
| Ruff lint/format, Bandit application scan, pip check, frontend lint, TypeScript/Vite production build | Passed; existing Vite large-chunk advisory remains |
| Controlled vulnerable fixture, all four real scanners | failed; 12 findings, 3 known High blockers and 3 unknown-severity advisories |
| Controlled clean fixture, all four real scanners | passed; zero findings |
| Actual frontend lock/source audit | passed; zero findings |
| Actual backend source + resolved environment audit | incomplete; four unknown-severity orjson advisories plus three Low source findings |
| New page visual/responsive review | Real application captures, dark/light, desktop/mobile; no document overflow at 1440/768/390/320 px |
| New page axe WCAG A/AA automated check | Zero detected violations at all eight theme/width combinations; gradient contrast requires manual review |

Focused tests cover threshold/clean gates, failed/missing scanners, absent/zero/
invalid CVSS, malformed/incomplete inventory, nested unresolved projects, symlink
boundaries, invalid aliases/command fields, process isolation, npm lifecycle-script
suppression, scanner budgets/output limits, Gemini failure/citation handling,
re-scan comparisons, recovery, concurrent audit rejection and Windows npm dispatch.
Controlled fixtures are in `backend/tests/fixtures/security/`; **never execute
`vulnerable/unsafe.py` or install its packages**. Tests scan private copies.

**Outstanding security blocker:** pip-audit 2.10.1 returned
`PYSEC-2026-4403`, `PYSEC-2026-4404`, `PYSEC-2026-4405`, `PYSEC-2026-4406` for
the tested `orjson==3.13.0` inventory, with no severity/CVSS/fix versions. No score,
safe upgrade or clean result has been inferred. Investigate the upstream advisory
and dependency chain locally; the shared gate remains incomplete. CI resolves its
own environment and may return different advisory results. Dependencies were not
automatically upgraded to conceal this blocker.

Native Windows PE build, executable smoke and real DPAPI verification require
Windows and were not run on this Linux machine. Existing source desktop/frozen
Bandit tests passed; the PR-triggered Windows packaging workflow must be checked
before acceptance. No release, tag or merge is created by M9.

Actual new-page screenshots (controlled Bandit fixture; missing Semgrep shown):
[desktop dark](images/devsecops-dark.png),
[mobile light](images/devsecops-mobile-light.png).

## Beginner local acceptance checklist

1. Check out the feature branch. Back up your stopped application's database.
   Use the existing source installation/start commands, or build on Windows using
   [the existing packaging guide](WINDOWS_PACKAGING.md). Do not merge or release yet.
2. Make a disposable copy of the controlled clean and vulnerable fixture folders.
   Authorize **only those copies** with distinct `AGENT_SCAN_ROOTS` aliases (or
   packaged `scan_roots`). Configure trusted optional scanners if you want full
   coverage. Restart and open **DevSecOps** from navigation.
3. Leave Gemini unchecked. Select the vulnerable copy: Run Audit stays disabled
   until consent is checked. Run it. With all tools available, expect Failed,
   actual rule/advisory IDs and file/line references. Missing CVSS must read
   Unavailable. No `must-not-run.txt`, node_modules, lock changes or source edits
   should appear in your fixture copy.
4. Open each finding's manual advice. In **your disposable copy only**, manually
   replace the unsafe Python code with `answer = 42` and use the clean fixture's
   dependency inventories. Re-check consent and choose Re-scan. With all four
   scanners completing, expect Passed and previous findings “not observed.” A
   missing scanner or network failure should instead give Incomplete. Compare
   evidence before concluding that any real project is fixed.
5. Restart/reload: audit history must persist. Test filters, keyboard access,
   mobile navigation, table horizontal scrolling and both themes. Compare known
   High findings under High versus Critical thresholds; unknowns still block a pass.
6. Temporarily configure a nonexistent scanner executable and restart. Confirm
   Unavailable/Incomplete, never Passed. Remove the test override afterward.
   Try an alias not configured in the backend: the API must deny it; the UI must
   never offer a free-form directory or command field.
7. Optionally configure Gemini using the existing secure workflow, refresh the
   page and explicitly opt in. Expect cited review suggestions or a clear
   unavailable state. Findings/gate must work with no key. Live provider quality
   and quota are for local acceptance; deterministic tests used controlled providers.
8. Exercise a normal monitoring capture, ML analysis, investigation, personalization
   change and report export. On Windows, run the existing build/smoke workflow,
   launch the resulting executable, verify history/preferences and stop cleanly.
   Review CI artifacts and the orjson blocker before approving release work.
