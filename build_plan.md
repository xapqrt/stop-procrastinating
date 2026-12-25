# Build plan - Stop Procrastinating (task-doing agent)
Written by work-engine 09:00 fire Fri Dec 25, 2026 (ran ~09:23 IST). Event Dec 25-30, 2026.
Free-only (bash), mock provider first, Sarvam key owner-gated (vault-only, never chat/logs).

## 1. Agent loop
Single-file Python 3 (stdlib only) so it runs anywhere with no deps:
- state: Session(goal, tasks[], step_idx, streak, log[])
- turn: plan -> act -> verify -> replan-on-failure (max 3 replans, then ask-user)
- procrastination angle: every task is shrunk to a 2-minute first step; the agent
  pings between turns and tracks a daily streak; skipped tasks shrink further.
- Provider interface (provider.py): plan(goal) -> steps; reflect(step, outcome) ->
  next-action verdict. Implementations: MockProvider (deterministic JSON playbook,
  canned chains keyed by goal keywords) and later SarvamProvider (same interface,
  real API; Rs0.50-cap smoke owner-gated before any real call).

## 2. Tool surface (mock first)
- notes: add/list markdown notes (JSON store)
- timer: pomodoro start/stop with a session log
- streak: day-streak read/increment (sqlite or JSON)
- plan: task list read/write (the loop writes here)
Mock tool results come from a scripted fixture file so evals are deterministic.

## 3. Eval harness
10 scripted procrastination scenarios (goals + expected tool-call sequences);
grade = did the loop produce the expected shrink-to-2min first step, replan on the
seeded failure, and a final summary. Score >= 8/10 before the Sarvam swap.

## 4. Sarvam integration (owner-gated, after evals pass)
Swap provider to Sarvam behind the same interface; env var read at runtime only
from the vault-written .env (0600); smoke = one Rs0.50-capped call, owner-gated.

## 5. Demo
CLI demo (python -m agent "write my physics lab report") + minimal web UI page;
README quickstart; short screen capture for the submission.
