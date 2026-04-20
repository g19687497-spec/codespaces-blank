# TODO.md — AI Data Copilot
## Task Tracker — Update every session

> See CLAUDE.md for the full plan. This file tracks progress only.

---

## DAY 1 — FOUNDATION (Apr 17)

- [ ] Register on wemakedevs.org — confirm submission slot
- [ ] Fill `.env` — verify `ANTHROPIC_API_KEY` with a 1-line API test
- [ ] `docker compose up -d` → verify OM at `localhost:8585`
- [ ] `createdb data_copilot` → run `schema.sql` → verify tables exist
- [ ] `python backend/db/seed_demo_data.py` → confirm data seeded
- [ ] `python backend/seed_openmetadata.py` → verify lineage in OM UI
- [ ] pip install all backend requirements
- [ ] `npm install` in frontend/ → verify Vite dev server starts

## DAY 2 — TOOL LAYER (Apr 18)

- [ ] `openmetadata_tools.py`: query_lineage_upstream, get_table_metadata, detect_data_anomaly
- [ ] `pipeline_tools.py`: fetch_pipeline_runs, check_schema_diff
- [ ] `embedding_tools.py`: search_past_incidents
- [ ] Test each tool function directly with assert statements

## DAY 3 — AGENTS 1 + 4 (Apr 19)

- [ ] `failure_agent.py` — Claude tool_use call
- [ ] `explain_agent.py` — Claude call, markdown output
- [ ] Wire: user_query → Agent 1 → Agent 4 → markdown
- [ ] Test: "Why is my revenue dashboard broken?" returns correct output

## DAY 4 — AGENTS 2 + 3 (Apr 20)

- [ ] `root_cause_agent.py` — walks OM lineage graph
- [ ] `fix_agent.py` — generates SQL CAST patch
- [ ] Wire full chain: Agent 1 → 2 → 3 → 4
- [ ] Test full chain end-to-end

## DAY 5 — FASTAPI + STREAMING (Apr 21)

- [ ] `main.py` — POST /chat with SSE streaming
- [ ] `orchestrator.py` — intent classification + agent routing
- [ ] GET /lineage/{table_fqn} route
- [ ] POST /apply-fix route
- [ ] Response cache for 5 demo queries
- [ ] RECORD BACKUP DEMO VIDEO

## DAY 6 — FRONTEND (Apr 22)

- [ ] ChatPanel.tsx — streaming chat interface
- [ ] StatusStream.tsx — animated step cards
- [ ] LineageGraph.tsx — React Flow visualization
- [ ] FixPreview.tsx — SQL diff + apply button
- [ ] Wire frontend to backend

## DAY 7 — DEMO HARDENING (Apr 23)

- [ ] Walk all 5 demo queries — fix every failure
- [ ] Verify cache populated — responses < 2 seconds
- [ ] RECORD FULL DEMO VIDEO

## DAY 8 — SUBMISSION MATERIALS (Apr 24)

- [ ] README.md (demo video above the fold)
- [ ] Deploy backend to Railway
- [ ] Deploy frontend to Vercel
- [ ] docs/demo_script.md, docs/judge_qa.md

## DAY 9 — SUBMIT (Apr 25)

- [ ] Full demo on deployed URL × 3
- [ ] Submit on wemakedevs.org
- [ ] Post on LinkedIn + Twitter

## DAY 10 — BUFFER (Apr 26)

- [ ] P0 bugs only — no new features
