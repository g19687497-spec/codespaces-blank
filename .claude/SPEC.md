# SPEC.md — DataCopilot: Self-Healing Data Stack
# The single source of truth for WHAT to build.
# If it's not in here, don't build it.

---

## 🎬 Demo Script (Read This First)
> The exact path judges will see. Everything else is secondary.
> This path must be BULLETPROOF.

**Scenario:** "Our revenue dashboard broke at 9 AM. Nobody knows why."

**Step 1:** Judge opens the Chat UI. Types: `"Why is my revenue dashboard broken?"`

**Step 2:** Failure Detection Agent fires — scans OpenMetadata via SDK, identifies that the `fct_revenue` dbt model has a schema drift (column `price` changed from INT → STRING yesterday at 11 PM).

**Step 3:** Root Cause Agent traverses the lineage graph — shows a visual lineage tree on screen:
```
raw_orders (Postgres) → stg_orders (dbt) → fct_revenue (dbt) → Revenue Dashboard (BI)
                                               ↑
                                     [SCHEMA DRIFT HERE]
```

**Step 4:** Explain Agent returns plain English in the chat:
> *"Your revenue dashboard broke because the `price` column in `fct_revenue` changed from INT to STRING at 11:02 PM yesterday. This caused 3 downstream dbt models to fail. 2 dashboards are now stale."*

**Step 5:** Fix Agent proposes a SQL patch + dbt model fix in the chat. Judge clicks **"Apply Fix"** → system marks the issue as resolved in OpenMetadata → pipeline retry is triggered.

**Step 6 (Bonus):** Judge types: `"Which tables affect our revenue metric?"` → lineage graph renders instantly with all upstream/downstream nodes highlighted.

**Step 7:** Health Check Agent confirms: all fixed models pass tests. Chat shows ✅ green status.

**Judges must feel:** *"This would have saved our data team 6 hours of debugging — and it just did it in 30 seconds."*

---

## 🔴 The Problem

**Who has this problem:** Data engineers, analysts, and engineering managers at mid-to-large companies using Airflow + dbt + Snowflake/Postgres

**Pain they feel today:** Dashboards break silently. Debugging requires manually tracing lineage across 5+ tools with no unified view. Fixes are slow, tribal knowledge-dependent, and undocumented.

**Pain score (1–10):** 9/10 — Data downtime directly blocks business decisions. Revenue reports, ops dashboards, and exec reviews all depend on this working.

**Proof it's real:**
1. A dbt model fails at midnight due to a schema change upstream. The analyst finds out at 9 AM when the dashboard shows "--". They spend 3 hours tracing which table changed and why.
2. An Airflow pipeline silently produces stale data (no failure, just wrong values). Nobody catches it for 2 days. Finance makes decisions on bad numbers.
3. A new engineer joins. They need to understand which tables feed the revenue metric. There's no documentation. They ask 4 people and spend a full day mapping it manually.

---

## 🟢 The Solution

**In one sentence:** DataCopilot monitors your entire data stack via OpenMetadata, detects failures and drift, and auto-generates fixes — all explainable through a plain-English chat interface.

**Core loop:**
```
Step 1: Trigger — user asks question OR anomaly detected by polling agent
Step 2: Failure Detection Agent scans OpenMetadata API for schema drift, pipeline failures, data quality issues
Step 3: Root Cause Agent traverses lineage graph to identify the origin node of the failure
Step 4: Explain Agent converts the technical chain of events into plain English
Step 5: Fix Agent generates SQL patch / dbt model fix / pipeline retry command
Step 6: Health Check Agent validates the fix and updates OpenMetadata status
Step 7: Chat UI returns full result + lineage visual to the user
```

**Better than today because:**
1. Zero manual tracing — lineage graph + root cause found in seconds, not hours
2. Fixes are generated AND validated automatically, not written from scratch
3. Any stakeholder (engineer, analyst, manager) can understand the issue — no SQL required

---

## 🎯 MVP Scope

### ✅ IN SCOPE

| # | Feature | Why It's Core |
|---|---------|--------------|
| 1 | Failure Detection Agent | Demo breaks without it — this is the trigger for everything |
| 2 | Root Cause Agent + Lineage Graph Viz | The "wow moment" — visual proof the system understands your data |
| 3 | Explain Agent + Chat UI | Makes it accessible to all three user types; judges must interact with it |
| 4 | Fix Agent (propose + apply) | The payoff — without this, it's just a fancy alert system |
| 5 | Health Check / Validation Agent | Closes the loop; proves the fix actually worked |

### ❌ OUT OF SCOPE

| Feature | Why Not Now |
|---------|------------|
| User authentication / multi-tenant login | V2 — adds 1–2 days, zero demo value |
| Historical analytics dashboard | V2 — not part of the fix loop |
| Slack / PagerDuty alerting integration | Nice-to-have, not core to demo story |
| Support for Airflow DAG auto-retrigger via API | Too many moving parts; simulate with mock trigger |
| Admin settings page / pipeline config UI | V2 — out of scope for MVP |
| Multi-LLM provider switching (OpenAI, Gemini) | Hardcode Claude/LangChain for now |
| Mobile UI | Not relevant for a data engineering tool |

---

## 👤 User Stories

**Core (demo path):**
1. As a data analyst, I want to ask "why is my dashboard broken?" in plain English so that I don't need to know SQL or Airflow to understand the issue.
2. As a data engineer, I want the system to show me the exact lineage node where failure originated so that I can fix it in minutes, not hours.
3. As an engineering manager, I want to see a one-line explanation of every active data issue so that I can communicate status to stakeholders without digging into logs.

**Secondary:**
4. As a data engineer, I want the Fix Agent to generate a ready-to-apply dbt patch so that I don't have to write the fix from scratch.
5. As any stakeholder, I want a Health Check confirmation after a fix is applied so that I know the pipeline is actually healthy again.

---

## 📊 Data Models

### PipelineIssue
- id: string — unique issue identifier (UUID)
- detected_at: datetime — when the issue was first detected
- source_table: string — OpenMetadata FQN of the originating table
- issue_type: enum["schema_drift", "pipeline_failure", "data_quality", "stale_data"] — category of failure
- affected_assets: list[string] — downstream table/dashboard FQNs impacted
- severity: enum["critical", "high", "medium"] — impact level
- status: enum["open", "fix_proposed", "fix_applied", "validated"] — lifecycle state
- raw_metadata: dict — raw payload from OpenMetadata API
- createdAt: datetime
- updatedAt: datetime

### AgentTask
- id: string — UUID
- issue_id: string — FK to PipelineIssue
- agent_type: enum["detection", "root_cause", "explain", "fix", "health_check"]
- input_payload: dict — what the agent received
- output_payload: dict — what the agent returned
- status: enum["pending", "running", "success", "failed"]
- duration_ms: int — how long the agent took
- createdAt: datetime

### LineageNode
- fqn: string — OpenMetadata Fully Qualified Name (e.g., `snowflake.prod.fct_revenue`)
- asset_type: enum["table", "pipeline", "dashboard", "dbt_model"]
- display_name: string
- upstream_fqns: list[string] — parent nodes
- downstream_fqns: list[string] — child nodes
- last_schema_hash: string — hash of column schema for drift detection
- is_failing: bool

### ChatMessage
- id: string — UUID
- session_id: string — conversation thread
- role: enum["user", "assistant"]
- content: string — message text
- linked_issue_id: string | null — FK to PipelineIssue if relevant
- lineage_snapshot: dict | null — serialized lineage sub-graph for this message
- createdAt: datetime

### ProposedFix
- id: string — UUID
- issue_id: string — FK to PipelineIssue
- fix_type: enum["sql_patch", "dbt_model_patch", "pipeline_retry", "schema_cast"]
- fix_content: string — the actual SQL or YAML patch
- applied: bool — whether the fix was applied
- validated: bool — whether the Health Check Agent confirmed success
- createdAt: datetime

---

## 🔌 External Services

| Service | Purpose | Endpoint / SDK | Free Tier? |
|---------|---------|---------------|-----------|
| OpenMetadata SDK | Fetch lineage, schema, pipeline status | `pip install openmetadata-sdk` / `http://localhost:8585/api/v1` | Yes (self-hosted) |
| OpenMetadata MCP Server | Agent tool interface to OpenMetadata | MCP stdio transport, local | Yes |
| Anthropic Claude API | LLM backbone for all agents | `https://api.anthropic.com/v1/messages` | No (paid, use credits) |
| LangChain / CrewAI | Agent orchestration framework | `pip install langchain crewai` | Yes |
| FastAPI | Backend REST + WebSocket server | Local `http://localhost:8000` | Yes |
| React + Vite | Chat UI + Lineage Graph frontend | Local `http://localhost:5173` | Yes |
| React Flow (or D3.js) | Lineage graph visualization | `npm install reactflow` | Yes |
| PostgreSQL (local) | Persist issues, tasks, chat history | `localhost:5432` | Yes |
| dbt Core (local) | Generate mock dbt models for demo data | `pip install dbt-postgres` | Yes |

---

## 🔗 API Routes

| Method | Route | What It Does | Auth? |
|--------|-------|-------------|-------|
| POST | /api/chat | Accepts user message, routes to agent orchestrator, returns response | No |
| GET | /api/issues | Lists all active PipelineIssues | No |
| GET | /api/issues/{id} | Returns single issue with full agent task history | No |
| POST | /api/issues/detect | Manually triggers Failure Detection Agent scan | No |
| GET | /api/lineage/{fqn} | Returns LineageNode graph for a given asset FQN | No |
| POST | /api/fix/{issue_id}/apply | Applies the ProposedFix for an issue | No |
| GET | /api/fix/{issue_id} | Returns proposed fix content | No |
| POST | /api/health-check/{issue_id} | Triggers Health Check Agent on a resolved issue | No |
| GET | /api/agents/status | Returns live status of all running agent tasks | No |
| WebSocket | /ws/chat/{session_id} | Streaming chat responses from agents | No |

---

## ✅ Definition of Done

- [ ] **Failure Detection Agent:** Given a seeded schema drift in OpenMetadata, agent detects and creates a PipelineIssue record within 10 seconds
- [ ] **Root Cause Agent:** Given a PipelineIssue, agent returns correct origin FQN and full lineage path from source to broken dashboard
- [ ] **Lineage Graph:** Lineage renders visually in the UI with upstream/downstream nodes, failure node highlighted in red
- [ ] **Explain Agent:** Plain-English explanation is accurate, readable by a non-technical stakeholder, and references the correct table + column
- [ ] **Fix Agent:** Generates a valid SQL patch or dbt model fix that, when applied, resolves the seeded issue
- [ ] **Apply Fix:** "Apply Fix" button executes the fix and updates PipelineIssue status to `fix_applied`
- [ ] **Health Check Agent:** After fix is applied, agent confirms all downstream models pass and returns ✅ status
- [ ] **Chat UI:** User can type any of the 3 demo queries and receive a complete response with lineage + explanation
- [ ] Demo path runs end-to-end without crash or console error
- [ ] README explains the project and how to run it in under 60 seconds

---

## ⚠️ Known Risks

| Risk | Likelihood | Mitigation |
|------|-----------|-----------|
| OpenMetadata local setup takes too long / breaks | High | Seed a Docker Compose file on Day 1; prepare a static JSON mock of the OpenMetadata API as fallback |
| MCP server for OpenMetadata not stable / hard to configure | Medium | Have a direct SDK fallback ready — agents call SDK directly if MCP fails |
| LangChain/CrewAI agent chaining is flaky or slow | Medium | Add timeouts + fallback to single-agent sequential calls; test chain on Day 2 |
| Claude API rate limits during live demo | Low | Pre-cache agent responses for demo scenario; use `claude-haiku` for fast agents |
| Lineage graph visualization too complex to build in time | Medium | Use React Flow with hardcoded layout as fallback; don't block demo on perfect viz |
| Fix Agent generates invalid SQL (hallucination) | Medium | Validate generated SQL against schema before showing; add "preview only" mode |
| Health Check Agent false positive (says fixed when broken) | Low | Run actual dbt test command against local DB to confirm; don't rely solely on LLM |
| 5 agents is too much to orchestrate reliably in 7 days | High | Build and test agents in isolation first (Days 1–3); integrate on Days 4–5 only |

---

## 📅 Build Timeline (7 Days)

| Phase | What Gets Built | Days |
|-------|----------------|------|
| **Day 1 — Foundation** | Docker Compose (OpenMetadata + Postgres), seed demo data (schema drift scenario), FastAPI skeleton, OpenMetadata SDK connection verified, MCP server running | Day 1 |
| **Day 2 — Detection + Lineage** | Failure Detection Agent (schema drift detection via SDK), LineageNode model, `/api/lineage` route, lineage graph UI component (React Flow) | Day 2 |
| **Day 3 — Root Cause + Explain** | Root Cause Agent (lineage traversal logic), Explain Agent (LLM prompt → plain English), ChatMessage model, `/api/chat` route, basic Chat UI | Day 3 |
| **Day 4 — Fix Agent** | Fix Agent (SQL patch + dbt model patch generation), ProposedFix model, `/api/fix` routes, "Apply Fix" button in UI, fix validation against local DB | Day 4 |
| **Day 5 — Health Check + Orchestration** | Health Check Agent, CrewAI agent orchestration wiring all 5 agents, `/api/health-check` route, WebSocket streaming for chat | Day 5 |
| **Day 6 — Integration + Demo Scenario** | Full demo path tested end-to-end, seed 2–3 additional failure scenarios, error states in UI, agent status panel in UI | Day 6 |
| **Day 7 — Polish + README** | UI polish (lineage highlights, status badges, loading states), README with setup guide, demo video/screenshots, final dry-run of demo script | Day 7 |
| **Total** | | **7 days** |

---

## 🧩 Agent Architecture Reference

```
User Query / Scheduled Poll
         │
         ▼
┌─────────────────────────┐
│   CrewAI Orchestrator   │  ← decides which agents to invoke and in what order
└─────────┬───────────────┘
          │
    ┌─────▼──────────────────────────────────────────┐
    │                                                │
    ▼                                                ▼
[Failure Detection Agent]                    [Chat Intent Router]
  └─ OpenMetadata SDK/MCP                      └─ Parses user query
  └─ Detects: schema drift,                    └─ Routes to correct
     pipeline fail, data quality                  agent chain
          │
          ▼
[Root Cause Agent]
  └─ Traverses lineage graph
  └─ Returns: origin FQN + path
          │
          ▼
[Explain Agent]
  └─ LLM: technical → plain English
  └─ Returns: human-readable explanation
          │
          ▼
[Fix Agent]
  └─ LLM: generates SQL/dbt patch
  └─ Validates against schema
  └─ Returns: ProposedFix
          │
          ▼
[Health Check Agent]
  └─ Runs dbt test / SQL validation
  └─ Updates OpenMetadata status
  └─ Returns: ✅ or ❌ with reason
```

---

*Generated for DataCopilot Hackathon — 7-day build window*
*Stack: Python + FastAPI + LangChain/CrewAI + OpenMetadata SDK/MCP + React*
