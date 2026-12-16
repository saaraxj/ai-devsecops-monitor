
# AppMonitor AI

> Original problem statement and design contract. Some roadmap requirements are
> historical or aspirational; current implemented behavior is documented in the
> [README](../README.md), [technical reference](TECHNICAL_REFERENCE.md) and
> [security audit guide](SECURITY_AUDITING.md).
## AI-Powered Application, System & Network Monitoring with Autonomous DevSecOps

**Project Type:** AI-Powered Performance Monitoring and DevSecOps System  
**Primary Platform:** Windows 10/11  
**Architecture:** React + FastAPI + Python Monitoring Engine + Agentic AI

---

# 1. PROJECT OVERVIEW

AppMonitor AI is a full-stack monitoring and intelligent investigation platform that captures application, system, and network performance metrics, detects anomalies, performs AI-assisted root cause analysis, and generates detailed performance reports.

The platform must support monitoring sessions where users select a target, start capturing activity, observe real-time measurements, stop capturing, and receive a report covering the monitoring interval.

The project combines two core requirements:

## 1.1 Performance Monitoring and AI Report Generation

Develop a reusable monitoring system capable of:

1. Attaching to running applications using process identifiers.
2. Monitoring overall system and network performance.
3. Capturing resource utilization, counters, and metrics.
4. Recording measurements throughout monitoring sessions.
5. Displaying real-time performance graphs.
6. Detecting unusual resource utilization and performance anomalies.
7. Generating statistical and graphical analytics.
8. Using AI to investigate observed performance issues.
9. Producing downloadable analysis reports.
10. Maintaining historical monitoring sessions.

## 1.2 Autonomous DevSecOps Agent

Develop an autonomous AI agent capable of:

1. Detecting or receiving performance and security anomalies.
2. Selecting appropriate investigation tools.
3. Retrieving relevant metrics and diagnostic information.
4. Inspecting application logs.
5. Running authorized security checks.
6. Correlating evidence to identify possible root causes.
7. Recommending corrective actions.
8. Requesting human approval for disruptive operations.
9. Executing approved, allowlisted actions.
10. Verifying and documenting investigation results.

The agent must demonstrate genuine tool-calling behavior.

A single LLM prompt that summarizes metrics does not satisfy the autonomous agent requirement.

---

# 2. DEVELOPMENT PRINCIPLES

The project must be developed incrementally.

Before modifying the repository, Codex must:

1. Inspect the existing codebase.
2. Read the README and implementation plan.
3. Identify implemented functionality.
4. Preserve working features.
5. Reuse existing modules where appropriate.
6. Avoid unnecessary architectural rewrites.
7. Maintain compatibility with existing APIs.
8. Run relevant tests after changes.
9. Document limitations and verification results.

This document is the permanent master specification.

It defines the final system requirements and development roadmap.

It must not be modified solely to reflect milestone progress.

Milestone progress belongs in:

`docs/IMPLEMENTATION_PLAN.md`

The scope of an individual development task will be specified in the corresponding Codex task prompt.

---

# 3. TECHNOLOGY STACK

## Frontend

- React.js
- Vite
- Tailwind CSS
- Recharts
- Axios
- Lucide React

## Backend

- Python 3.12
- FastAPI
- WebSockets
- psutil
- httpx
- SQLAlchemy
- SQLite

## Data Analytics

- Pandas
- NumPy
- scikit-learn
- Statistical anomaly detection
- Isolation Forest

## Agentic AI

- Google Gemini API
- LangGraph
- LangChain Google Generative AI integration
- Tool-calling workflows
- Human-in-the-loop approval

## DevSecOps

- Bandit
- Semgrep
- GitHub Actions
- pytest
- Dependency vulnerability scanning

## Reporting

- ReportLab
- Matplotlib or Plotly
- PDF generation
- CSV export

## Optional Windows Integrations

- Windows Performance Counters
- Windows Event Logs
- pywin32
- Windows Performance Data Helper APIs

Optional integrations must degrade gracefully when unavailable.

---

# 4. SYSTEM ARCHITECTURE

The system must follow a modular architecture.

React Dashboard
    |
    v
FastAPI Backend
    |
    +-- Monitoring Session Manager
    |
    +-- Application Metrics Collector
    |
    +-- System Metrics Collector
    |
    +-- Network Metrics Collector
    |
    +-- Disk Metrics Collector
    |
    +-- SQLite Database
    |
    +-- Analytics Engine
    |
    +-- Anomaly Detection Engine
    |
    +-- LangGraph DevSecOps Agent
    |       |
    |       +-- Metrics Investigation Tool
    |       +-- Process Inspection Tool
    |       +-- Log Investigation Tool
    |       +-- Security Scanning Tool
    |       +-- Root Cause Analysis
    |       +-- Approval and Verification
    |
    +-- Report Generation Engine
            |
            +-- Statistical Tables
            +-- Performance Graphs
            +-- Anomaly Summary
            +-- AI Investigation Findings
            +-- Recommendations
            +-- PDF / CSV Export

The frontend communicates with FastAPI through REST APIs and WebSockets.

All monitoring, analytics, AI, and security operations must execute in the backend.

The frontend must never receive Gemini API credentials.

---

# 5. MONITORING MODES

The platform must support two monitoring modes.

## 5.1 Application Monitoring

Users must be able to select a running application or process using its PID.

The system must capture available process-level metrics:

- Process name
- Process ID
- Process creation time
- Process status
- CPU utilization
- Memory usage
- Resident Set Size (RSS)
- Virtual memory usage where supported
- Thread count
- Available process I/O counters
- Process termination events

The system must support applications written in different programming languages without requiring source-code modification for basic process monitoring.

### Process Identity

Process identity must use both PID and process creation time where available.

This prevents accidentally monitoring an unrelated process if the operating system reuses a PID.

### CPU Semantics

Document whether process CPU utilization is normalized to one logical CPU or the entire machine.

Do not silently compare process CPU percentages exceeding 100% against a system-wide 0–100% scale.

### Limitations

Basic process monitoring does not provide:

- Exact function-level execution profiling
- Reliable attribution of all network traffic to arbitrary processes
- Automatic application-level HTTP latency measurements
- Automatic access to every application's internal logs

These capabilities require additional instrumentation or platform-specific integrations.

Unsupported measurements must be labeled unavailable rather than fabricated.

---

## 5.2 System and Network Monitoring

Users must be able to monitor the entire machine independently of a selected process.

### System CPU Metrics

Capture:

- Overall CPU utilization
- Per-core utilization where available
- CPU utilization trends

### System Memory Metrics

Capture:

- Total physical memory
- Used memory
- Available memory
- Memory utilization percentage
- Memory usage trends

### Network Metrics

Capture available counters:

- Bytes sent
- Bytes received
- Packets sent
- Packets received
- Network errors
- Dropped packets
- Upload rate
- Download rate
- Total uploaded bytes during a session
- Total downloaded bytes during a session

Use `psutil.net_io_counters()` for system-wide or interface-level measurements.

Network rates must be calculated from counter differences using actual elapsed time.

download_rate =
    delta_bytes_received / elapsed_seconds

upload_rate =
    delta_bytes_sent / elapsed_seconds

Handle:

- Counter resets
- Counter wraparound where applicable
- Missing samples
- Invalid elapsed intervals
- Network interface changes
- Network interface availability

Clearly distinguish:

- System-wide traffic
- Network-interface traffic
- Process-specific traffic, only when accurately supported

Do not attribute system-wide network traffic to an individual application.

### Disk Metrics

Capture available measurements:

- Disk bytes read
- Disk bytes written
- Disk read rate
- Disk write rate
- Disk utilization where available
- Available disk storage

Use `psutil.disk_io_counters()` and `psutil.disk_usage()` where appropriate.

Distinguish cumulative disk I/O counters from instantaneous transfer rates.

### Optional Windows Diagnostics

Support optional Windows-specific integrations where practical:

- Windows Performance Monitor counters
- Windows application event logs
- Additional process diagnostics

Windows Event Viewer logs and Windows Performance Counters must be treated as separate data sources.

The application must remain functional when optional Windows integrations are unavailable.

---

# 6. MONITORING SESSION MANAGEMENT

Monitoring must be organized into independent sessions.

Each session must contain:

- Unique session ID
- Monitoring mode
- Target process information, if applicable
- Start timestamp
- Stop timestamp
- Duration
- Sampling interval
- Session status
- Metric samples
- Analytics summary
- Detected anomalies
- Investigation references
- Report references

## 6.1 Start Capture

When the user starts monitoring:

1. Validate the monitoring mode.
2. Validate the selected process where applicable.
3. Create a monitoring session.
4. Record the session start timestamp.
5. Capture initial cumulative counter values.
6. Start periodic metric collection.
7. Persist timestamped measurements.
8. Stream measurements to the dashboard.

## 6.2 Active Capture

During monitoring:

- Display live measurements.
- Update graphs.
- Persist metric samples.
- Record collection errors.
- Handle temporary metric unavailability.
- Handle process termination.
- Avoid blocking the frontend.

Monitoring must continue independently of dashboard rendering.

A temporary frontend disconnection must not automatically discard the monitoring session.

## 6.3 Stop Capture

When the user stops monitoring:

1. Stop the collection loop.
2. Record the final timestamp.
3. Save final measurements.
4. Finalize the monitoring session.
5. Calculate session statistics.
6. Detect anomalies.
7. Initiate the configured AI investigation workflow.
8. Generate the session report.
9. Make the report available for viewing and download.

Report generation may run asynchronously.

Supported session and report states should include:

- Created
- Capturing
- Stopping
- Analyzing
- Investigating
- Generating report
- Completed
- Failed

If AI services fail, collected data and deterministic analytics must remain available.

Use explicit, documented state transitions and prevent duplicate Stop operations from corrupting session data.

---

# 7. PERFORMANCE ANALYTICS ENGINE

Implement a reusable analytics engine.

All calculations must use actual collected measurements.

## CPU Analytics

- Average CPU utilization
- Minimum CPU utilization
- Maximum CPU utilization
- Peak CPU timestamp
- CPU usage trends
- Sustained high-utilization periods

## Memory Analytics

- Average memory consumption
- Minimum memory consumption
- Peak memory consumption
- Net memory change
- Memory growth rate
- Sustained memory growth periods

## Network Analytics

- Total bytes uploaded during the session
- Total bytes downloaded during the session
- Average upload rate
- Average download rate
- Peak upload rate
- Peak download rate
- Network error counter changes
- Packet drop counter changes

## Disk Analytics

- Total bytes read
- Total bytes written
- Average read/write rates
- Peak disk activity

## General Analytics

- Session duration
- Number of collected samples
- Sampling interval statistics
- Missing measurements
- Moving averages
- Trends
- Metric availability

Use elapsed-time-aware calculations for rate metrics.

Handle missing values, irregular sampling intervals, and insufficient data.

Do not treat unavailable values as zero unless zero is a valid observed measurement.

---

# 8. ANOMALY DETECTION ENGINE

Implement both statistical and machine learning approaches.

## 8.1 Rule-Based Detection

Detect:

- CPU spikes
- Sustained high CPU usage
- Rapid memory growth
- Sustained memory growth
- Unusual thread-count changes
- Network bandwidth spikes
- Network error increases
- Abnormal disk activity

Use configurable thresholds.

Support duration-based conditions to reduce false positives.

Do not classify every brief resource spike as critical.

Increasing memory usage must not automatically be labeled a memory leak.

## 8.2 Isolation Forest

Implement Isolation Forest using scikit-learn.

Requirements:

- Train on suitable baseline data.
- Prefer predominantly normal monitoring samples.
- Support numerical multivariate features.
- Handle missing values.
- Apply consistent preprocessing.
- Persist trained models.
- Load models for inference.
- Avoid retraining on every incoming sample.
- Prevent training/test leakage.
- Fall back to rule-based detection when no suitable model exists.

Maintain separate models or feature configurations when process and system monitoring metrics are incompatible.

Do not compare anomaly scores from incompatible feature spaces as if they were directly equivalent.

## 8.3 Dataset Strategy

Primary data source:

Live monitoring data captured by AppMonitor AI.

Secondary data source:

Controlled workload scenarios with known anomaly labels.

Optional external benchmark:

Numenta Anomaly Benchmark.

External benchmark data must be mapped to compatible features before evaluation.

A large external dataset must not be mandatory for basic operation.

## 8.4 Anomaly Records

Each anomaly must contain:

- Unique anomaly ID
- Session ID
- Timestamp
- Metric or metrics involved
- Detection method
- Observed values
- Expected baseline where available
- Severity
- Explanation
- Supporting evidence

Supported severity levels:

- Low
- Medium
- High
- Critical

Severity must be based on documented rules rather than arbitrary LLM assertions.

Avoid duplicate alerts for the same ongoing condition.

---

# 9. AUTONOMOUS DEVSECOPS AGENT

Implement a stateful autonomous investigation agent using LangGraph and Gemini.

The agent must perform actual tool calls.

## 9.1 Agent Responsibilities

The agent must:

1. Receive anomaly information.
2. Retrieve relevant monitoring history.
3. Choose appropriate diagnostic tools.
4. Inspect process and system information.
5. Retrieve available application logs.
6. Run authorized security checks where relevant.
7. Correlate evidence.
8. Generate root cause hypotheses.
9. Recommend corrective actions.
10. Request approval for disruptive operations.
11. Execute approved, allowlisted actions.
12. Verify results.
13. Save investigation history.

## 9.2 Required Tools

### Metrics Investigation Tool

Retrieve CPU, memory, network, disk, and anomaly history.

### Process Inspection Tool

Retrieve authorized process metadata and resource information.

### Log Investigation Tool

Retrieve relevant logs from configured and authorized sources.

### Security Scanning Tool

Run Bandit or Semgrep against authorized source-code paths.

### Verification Tool

Execute predefined, approved verification checks.

## 9.3 Agent Workflow

Anomaly
    |
    v
Collect Evidence
    |
    v
Select Diagnostic Tools
    |
    v
Execute Authorized Tools
    |
    v
Analyze Findings
    |
    v
Generate Root Cause Hypotheses
    |
    v
Recommend Actions
    |
    v
Human Approval When Required
    |
    v
Execute Permitted Action
    |
    v
Verify Outcome
    |
    v
Store Investigation Record

The agent must maintain structured state and record its decisions and tool results.

## 9.4 Security Requirements

- No unrestricted shell execution.
- No arbitrary process termination.
- No unapproved system configuration changes.
- No deletion of user files.
- No credential exposure.
- No unrestricted filesystem access.
- Restrict security scans to authorized paths.
- Validate tool arguments.
- Record tool execution evidence.
- Enforce human approval for disruptive actions.
- Revalidate permissions before executing approved actions.

The LLM must not be trusted to enforce security boundaries by itself.

All permissions and restrictions must be enforced by backend code.

## 9.5 Investigation Quality

AI findings must distinguish:

- Confirmed observations
- Correlated evidence
- Possible root causes
- Unverified hypotheses
- Recommended next steps

Do not present speculative explanations as confirmed causes.

The system must continue collecting metrics when Gemini is unavailable.

---

# 10. AI-POWERED REPORT GENERATION

Generate reports for completed monitoring sessions.

Reports must cover the exact monitoring interval.

## 10.1 Session Information

Include:

- Monitoring mode
- Application name, if applicable
- Process ID, if applicable
- Start timestamp
- End timestamp
- Duration
- Sampling interval

## 10.2 Performance Summary

Include tables containing:

- Metric name
- Average value
- Minimum value
- Maximum value
- Relevant total or change
- Measurement unit

Only include applicable statistics.

Do not report averages for cumulative counters when session totals or rates are more meaningful.

## 10.3 Performance Graphs

Include available graphs for:

- CPU utilization
- Memory consumption
- Network upload/download rates
- Disk read/write rates
- Anomaly timestamps

## 10.4 Anomaly Summary

Include:

- Anomaly type
- Timestamp
- Severity
- Detection method
- Observed values
- Supporting evidence

## 10.5 AI Investigation Findings

Include:

- Key observations
- Possible root causes
- Evidence
- Investigation tools used
- Security findings where applicable
- Uncertainty and limitations

## 10.6 Recommendations

Provide actionable recommendations for:

- Performance optimization
- Resource management
- Reliability
- Security
- Further investigation

## 10.7 Report Formats

Required:

- PDF report
- Dashboard report view
- CSV metrics export

Reports must use actual collected data.

If Gemini is unavailable, generate a deterministic report containing statistical analysis, charts, and detected anomalies.

Clearly mark AI investigation as unavailable or incomplete.

---

# 11. REACT DASHBOARD

Build a responsive, professional dashboard.

## Main Sections

- Dashboard
- Application Monitoring
- System & Network Monitoring
- Analytics
- Anomalies
- AI Investigation
- Reports
- Settings

## Application Monitoring

Display:

- Running process list
- Process search
- PID selection
- Start/Stop controls
- CPU graph
- Memory graph
- Thread count
- Process details

## System & Network Monitoring

Display:

- System CPU utilization
- RAM utilization
- Network bytes sent/received
- Upload/download rates
- Network activity graphs
- Disk activity
- Available network interfaces

## Analytics

Display:

- Session summaries
- Historical charts
- Statistical metrics
- Trends
- Anomaly markers
- Session comparisons where supported

## AI Investigation

Display:

- Investigation status
- Detected anomalies
- Tools executed
- Evidence collected
- Root cause hypotheses
- Recommendations
- Approval requests
- Verification outcomes

## Reports

Display:

- Historical reports
- Report generation status
- Report preview
- PDF download
- CSV export

## UI Requirements

- Responsive design
- Clear metric units
- Consistent visual styling
- Loading indicators
- Empty states
- Error handling
- No fabricated monitoring metrics
- Clear metric scope labels
- Clear report generation progress

The dashboard must render a useful error state when the backend is unavailable rather than displaying a blank page.

---

# 12. DATABASE DESIGN

Use SQLite with SQLAlchemy.

Extend the existing schema safely.

Suggested logical entities follow.

## MonitoringSession

- id
- mode
- process_id
- process_name
- process_create_time
- started_at
- ended_at
- sampling_interval
- status

## MetricSample

- id
- session_id
- timestamp
- metric_scope
- metric_name
- metric_value
- unit
- interface_or_device_identifier

## Anomaly

- id
- session_id
- timestamp
- anomaly_type
- detection_method
- severity
- observed_value
- description
- evidence

## Investigation

- id
- session_id
- anomaly_id
- status
- findings
- recommendations
- tool_execution_log

## Report

- id
- session_id
- status
- generated_at
- file_path

Metric scopes must distinguish:

- Process
- System
- Network interface
- Disk/device

These entities are logical requirements.

The exact schema may be adapted to existing models.

Use safe migrations when changing persistent database structures.

Do not destroy historical monitoring data.

---

# 13. BACKEND API

Preserve existing endpoints wherever possible.

Suggested endpoints:

GET /api/processes

GET /api/system/info

POST /api/monitor/start

POST /api/monitor/stop

GET /api/monitor/status

GET /api/sessions

GET /api/sessions/{session_id}

GET /api/sessions/{session_id}/metrics

GET /api/sessions/{session_id}/analytics

GET /api/sessions/{session_id}/anomalies

POST /api/sessions/{session_id}/investigate

GET /api/investigations/{investigation_id}

POST /api/investigations/{investigation_id}/approve

GET /api/reports/{session_id}

GET /api/reports/{session_id}/download

WebSocket:

/ws/monitor/{session_id}

Routes are suggestions and must be reconciled with the existing API.

Requirements:

- Validate request parameters.
- Return meaningful HTTP errors.
- Use consistent response schemas.
- Avoid breaking existing clients.
- Restrict sensitive diagnostic operations.
- Protect against unauthorized actions.
- Handle duplicate requests safely.

---

# 14. SAMPLE APPLICATIONS AND DATASETS

Create safe, controlled demonstration workloads.

## Normal Workload

Stable resource utilization.

## CPU Spike

Bounded CPU-intensive computation.

## Memory Growth

Controlled, limited memory allocation.

## Thread Spike

Temporary increase in thread count.

## Network Activity

Controlled traffic using a local HTTP server and client.

## Disk Activity

Temporary file reads and writes within a safe test directory.

## Application Errors

Structured application logs containing known error events.

All scenarios must:

- Be reproducible.
- Have bounded resource consumption.
- Include cleanup.
- Work on Windows where applicable.
- Avoid modifying important user files.
- Provide known scenario labels for evaluation.

---

# 15. TESTING AND VALIDATION

## Monitoring Tests

- Process discovery
- Process identity validation
- Start/Stop lifecycle
- CPU collection
- Memory collection
- System monitoring
- Network counter calculations
- Disk counter calculations
- Process termination
- Permission errors

## Analytics Tests

- Statistical summaries
- Counter deltas
- Transfer rates
- Missing values
- Irregular sampling intervals
- Moving averages
- Trend calculations

## Anomaly Detection Tests

- CPU spikes
- Sustained high CPU
- Memory growth
- Network anomalies
- Disk anomalies
- Isolation Forest training
- Isolation Forest inference
- Duplicate alert suppression

## Agent Tests

- Diagnostic tool selection
- Tool argument validation
- Security scan integration
- Approval workflow
- Tool execution logs
- Gemini failure handling

## Reporting Tests

- PDF generation
- Session timestamp accuracy
- Correct statistics
- Graph generation
- Missing data handling
- CSV export

## Frontend Tests

- Monitoring mode selection
- Start/Stop controls
- Chart rendering
- API failure states
- Anomaly visualization
- Report download

## Validation Rules

Run relevant tests after every implementation change.

Preserve existing test coverage.

Use deterministic fixtures where practical.

Do not claim successful validation unless tests actually ran.

Cloud tests do not replace local Windows verification.

---

# 16. SECURITY AND DEVSECOPS

Implement:

- GitHub Actions CI
- Backend tests
- Frontend tests
- Bandit security scanning
- Semgrep security scanning
- Dependency vulnerability checks
- Environment variable validation
- Secret protection
- Safe diagnostic logging
- Restricted agent tools

Store Gemini credentials in backend environment variables.

Use:

backend/.env

Provide:

backend/.env.example

Never commit actual API keys.

Exclude local secrets, databases, generated reports, and temporary artifacts from version control where appropriate.

Security findings must be recorded accurately.

Do not classify a successful security scan as proof that an application is free from vulnerabilities.

---

# 17. DEVELOPMENT ROADMAP

The project is divided into six milestones.

The master specification defines the objectives of each milestone.

Current progress must be maintained separately in `docs/IMPLEMENTATION_PLAN.md`.

## Milestone 1: Application Monitoring Foundation

Deliverables:

- React dashboard
- FastAPI backend
- Process discovery
- PID selection
- Start/Stop monitoring
- CPU monitoring
- Memory monitoring
- Thread monitoring
- SQLite persistence
- Live charts
- Basic tests

## Milestone 2: Extended System and Network Monitoring

Deliverables:

- System-wide CPU monitoring
- System memory monitoring
- Network counters
- Upload/download rates
- Network traffic graphs
- Disk activity monitoring
- System & Network monitoring mode
- Session-level counter deltas
- Extended metric persistence
- Windows-compatible error handling

## Milestone 3: Analytics and Anomaly Detection

Deliverables:

- Session analytics
- Statistical summaries
- Moving averages
- CPU anomaly detection
- Memory anomaly detection
- Network anomaly detection
- Disk anomaly detection
- Isolation Forest
- Anomaly persistence
- Historical analytics dashboard

## Milestone 4: Autonomous DevSecOps Agent

Deliverables:

- LangGraph workflow
- Gemini integration
- Diagnostic tool calling
- Metrics investigation
- Log investigation
- Security scanning
- Root cause hypotheses
- Recommendations
- Human approval
- Verification and audit logging

## Milestone 5: AI Report Generation

Deliverables:

- Session summary tables
- Performance graphs
- Anomaly summaries
- AI findings
- DevSecOps investigation summary
- PDF generation
- CSV export
- Report history
- Automatic report generation after Stop
- Graceful fallback without Gemini

## Milestone 6: Integration and Final Validation

Deliverables:

- End-to-end testing
- Windows verification
- CI/CD validation
- Performance testing
- Controlled anomaly demonstrations
- Error handling improvements
- Documentation
- Final README
- Reproducible demo instructions
- Final integration verification

Milestones should be implemented sequentially unless an individual task explicitly specifies otherwise.

Each milestone must be tested and reviewed before progressing.

---

# 18. DEFINITION OF DONE

The completed platform must allow users to:

1. Launch the React dashboard.
2. Select Application Monitoring or System & Network Monitoring.
3. Select a running process when applicable.
4. Start capturing measurements.
5. View live resource metrics.
6. Observe supported CPU, memory, network, and disk activity.
7. Stop capturing measurements.
8. Review analytics for the completed session.
9. View detected anomalies.
10. Review AI investigation findings.
11. Inspect autonomous agent tool execution evidence.
12. Review corrective recommendations.
13. Approve disruptive actions before execution.
14. Download a PDF analysis report.
15. Export monitoring data as CSV.
16. Review historical sessions.

The system must use real monitoring measurements.

Unsupported metrics must be marked unavailable.

The autonomous agent must execute actual diagnostic tools.

Reports must distinguish confirmed findings from hypotheses.

---

# 19. CODEX DEVELOPMENT INSTRUCTIONS

Codex must follow these rules throughout development:

1. Read this master specification before implementation.
2. Inspect existing code before making changes.
3. Preserve previously completed functionality.
4. Avoid rebuilding the application unnecessarily.
5. Implement only the scope defined in the current task prompt.
6. Maintain modular architecture.
7. Keep frontend and backend responsibilities separate.
8. Use real measurements.
9. Do not fabricate monitoring data.
10. Handle Windows limitations honestly.
11. Clearly distinguish process and system metrics.
12. Never fabricate per-process network traffic.
13. Protect API keys and credentials.
14. Enforce agent permissions in backend code.
15. Require approval for disruptive operations.
16. Run relevant tests and builds.
17. Document known limitations.
18. Update implementation progress documentation.
19. Prepare changes for review.
20. Preserve compatibility with completed milestones.

Do not modify this master specification unless the project requirements or architecture are explicitly changed.

Do not use this document as a record of temporary milestone status.

Individual Codex task prompts determine the active development scope.

---

# 20. DOCUMENTATION MANAGEMENT

Maintain the following documents:

## docs/CODEX_PROJECT_SPEC.md

Permanent master specification.

Update only when project requirements or architecture change.

## docs/IMPLEMENTATION_PLAN.md

Tracks:

- Milestone progress
- Completed tasks
- Pending tasks
- Technical decisions
- Known issues
- Verification status

Update after each milestone.

## README.md

Documents:

- Project overview
- Prerequisites
- Installation
- Environment variables
- Backend startup
- Frontend startup
- Monitoring instructions
- Testing commands
- Known limitations

Update when functionality or setup instructions change.

## CHANGELOG.md

Optional record of major features, fixes, and changes.

---

# 21. FINAL PROJECT EXPECTATIONS

AppMonitor AI must demonstrate a complete monitoring and intelligent investigation workflow.

The final system should connect:

Application and System Monitoring
    |
    v
Performance Data Collection
    |
    v
Analytics and Anomaly Detection
    |
    v
Autonomous DevSecOps Investigation
    |
    v
AI-Based Root Cause Analysis
    |
    v
Recommendations and Approval
    |
    v
Performance Report Generation

The implementation must prioritize:

- Correctness
- Real measurements
- Reliability
- Security
- Explainability
- Maintainability
- Reproducible testing

The final product should function as an integrated monitoring platform rather than a collection of disconnected demonstrations.

# END OF MASTER SPECIFICATION
