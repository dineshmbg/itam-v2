# Server Monitoring Portal - planning pack

Planning only. **No application code has been written and no server, device or subnet has been contacted.**
Created 2026-11-24 from `Server Monitoring Portal - Coding-Agent Build Prompt.md`.

| File | What it is |
|---|---|
| [00-session-log.md](00-session-log.md) / `session-log.xlsx` | Every request, finding, decision, question and answer of this session (generated) |
| [01-prompt-understanding.md](01-prompt-understanding.md) | The prompt decomposed: asks, facts, hard rules |
| [02-findings-conflicts.md](02-findings-conflicts.md) | 15 findings with evidence (conflicts, risks) (generated) |
| [03-enhanced-prompt.md](03-enhanced-prompt.md) | Improved, copy-ready build prompt |
| [04-suggestions.md](04-suggestions.md) | Additions beyond the original, with reasons |
| [05-architecture-design.md](05-architecture-design.md) | Architecture, data model, engines, security, tests |
| [06-implementation-plan.md](06-implementation-plan.md) | Phases P0-P8, tasks, gates, rollout |
| [07-open-questions.md](07-open-questions.md) | 20 questions, each with a recommended default (generated) |

## How the log works
`session-log.json` is the source. After each turn, entries are added with
`portal\.venv\Scripts\python docs\monitoring-portal\session_log.py add docs\monitoring-portal\log-inputs\<batch>.json`
which regenerates `00-`, `02-`, `07-` and the Excel file together so they never disagree. Do not edit those three by hand.

## Next step
Reply **"accept defaults"** or answer Q-01..Q-05, Q-07, Q-15, Q-20 (listed at the top of `06-implementation-plan.md`). Phase 0 starts only after that.
