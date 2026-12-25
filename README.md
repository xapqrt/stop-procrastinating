# stop-procrastinating

Task-doing agent for the Sarvam Year-End Hackathon (Dec 25-30, 2026).
It shrinks any goal to a 2-minute first step, runs plan -> act -> verify ->
replan (max 3), and asks the user only when it is truly stuck. A daily streak
and a pomodoro timer keep momentum honest.

Status: core loop + eval harness shipped, mock provider. Sarvam API
integration waits for the vaulted key (owner-gated). Free-only, zero spend.

![demo](docs/demo.gif)

## Quickstart (stdlib only, no deps)

python3 -m agent "write my physics lab report"

Each turn prints one JSON line; the last line is the summary (steps done,
streak). State lands in AGENT_STATE (default ~/.agent_state): plan.json,
notes.json, timer.json, streak.json.

## Tests

python3 -m unittest discover -p "test_*.py"    # 10 unit tests
python3 evals.py                               # 10 scenarios, gate >= 8/10

## Layout

- agent.py       Session loop (plan/act/verify/replan, ask_user hand-off)
- provider.py    Provider interface + MockProvider (deterministic JSON playbook)
- playbook.json  canned chains: report / study / generic fallback
- tools.py       mock tool surface: notes, timer, streak, plan (file-backed)
- scenarios.json + evals.py + evals_results.json
                 eval harness, current score 10/10 GATE PASS
- build_plan.md  full build plan (loop, tools, evals, Sarvam swap, demo)
- webdemo.py     one-form demo page: GET / (form), GET /run?goal=... (result page), POST /run (JSON)
- docs/demo.gif  captured demo (form -> full run result)

## Sarvam swap (owner-gated)

The real provider lands behind the same Provider interface once the key is in
the vault: SarvamProvider(env) reads SARVAM_API_KEY at runtime from .env
(0600), smoke-tested with one Rs0.50-capped call after the eval gate. Until
then the mock provider drives everything, so the repo runs with zero keys.
