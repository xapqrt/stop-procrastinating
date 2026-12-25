# stop-procrastinating - submission notes (local draft, publish per-item owner-gated)

Track: Sarvam Year-End Hackathon, Stop Procrastinating (event Dec 25-30, 2026).
Build: task-doing agent that shrinks every goal to a 2-minute first step, runs
plan -> act -> verify -> replan (max 3), hands back to the user when stuck, and
backs it with a daily streak + pomodoro timer. Free-only build, zero spend.

## What works today
- CLI: python3 -m agent "write my physics lab report" (5-step chain, JSON lines)
- Web demo: python3 webdemo.py -> one-form page, POST /run returns turns+summary
- Tools: notes / timer / streak / plan, file-backed JSON, stdlib only
- Deterministic MockProvider (JSON playbook: report / study / generic fallback)

## Verification
- Unit: 6/6 green (2-min shrink, generic fallback, full-scenario run,
  seeded-failure 3-replan ask_user, streak once-per-day, timer roundtrip)
- Web demo: 4/4 tests green (page served, /run full chain, empty goal 400, 404)
- Eval harness: 10/10 GATE PASS (evals_results.json), gate >= 8/10 required
  before the Sarvam swap

## Sarvam integration plan (owner-gated, after the eval gate)
- SarvamProvider behind the same Provider interface; key read at runtime from
  .env (0600, vault-only, never in chat/logs); one Rs0.50-capped smoke call
  before any real use; free credits verified at 1,100.00 on Dec 25 00:10 IST.

## Remaining for submission
- Record demo GIF / screenshots from the web demo (local asset)
- Owner-gated: repo push, Indus platform login, API key vaulting
