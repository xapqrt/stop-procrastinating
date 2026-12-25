# stop-procrastinating

A task-doing agent that beats procrastination by shrinking any goal to a
2-minute first step, then actually running it. Built for the Sarvam Year-End
Hackathon, Stop Procrastinating (Dec 25-30, 2026). Free-only build, zero spend.

Give it "write my physics lab report" and it plans the chain, executes it
step by step (plan -> act -> verify -> replan, max 3), asks you only when it
is truly stuck, and keeps the streak honest with a daily streak + a pomodoro
timer. Every turn prints one JSON line; the last line is the summary.

## Demo

![demo](docs/demo.gif)

Form in, full run out: the goal shrinks to a 2-minute first step and the loop
runs to 4/4 with a streak increment.

## Features

- 2-minute shrink: every goal opens with one step you can start right now
- Autonomous loop with a hard hand-off: replans up to 3 times, then asks you
- Momentum tools: file-backed notes, pomodoro timer, once-per-day streak
- One-form web demo (stdlib only): GET / form, POST /run JSON, GET /run?goal= result page
- Deterministic mock provider so the repo runs with zero keys

## Quickstart (stdlib only, no deps)

python3 -m agent "write my physics lab report"
python3 -m agent --plan "revise chapter 4"   # peek at the plan without running

Each turn prints one JSON line; the last line is the summary (steps done,
streak). State lands in AGENT_STATE (default ~/.agent_state): plan.json,
notes.json, timer.json, streak.json.

python3 webdemo.py    # then open http://127.0.0.1:8137

## Verification

- 12 unit tests green: 2-minute shrink, generic fallback, full-scenario run,
  seeded-failure 3-replan ask_user hand-off, streak once-per-day, timer
  roundtrip, web demo page/run/400/404
- eval harness: 10/10 GATE PASS (gate >= 8/10 required before the Sarvam swap)
- web demo smoke: form served, /run full chain -> done, empty goal 400

## Layout

- agent.py       Session loop (plan/act/verify/replan, ask_user hand-off)
- provider.py    Provider interface + MockProvider (deterministic JSON playbook)
- playbook.json  canned chains: report / study / generic fallback
- tools.py       mock tool surface: notes, timer, streak, plan (file-backed)
- webdemo.py     one-form demo page (GET /, POST /run, GET /run?goal=)
- scenarios.json + evals.py + evals_results.json
                 eval harness, current score 10/10 GATE PASS
- build_plan.md  full build plan (loop, tools, evals, Sarvam swap, demo)
- docs/demo.gif  captured demo (form -> full run result)

## Sarvam swap (owner-gated)

The real provider lands behind the same Provider interface once the key is in
the vault: SarvamProvider(env) reads SARVAM_API_KEY at runtime from .env
(0600), smoke-tested with one Rs0.50-capped call after the eval gate. Until
then the mock provider drives everything, so the repo runs with zero keys.
