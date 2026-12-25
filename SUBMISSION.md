# Submission checklist (Sarvam Year-End Hackathon, event Dec 25-30)

Ready in the repo:

- Agent loop: plan, act, verify, replan (max 3), then ask the user; every plan
  starts with a 2-minute first step and failed steps shrink further.
- Tools: notes, timer, streak, plan (file-backed JSON state).
- Panic mode: --panic collapses the plan to one 2-minute step and starts the
  timer; web demo has the same switch (form checkbox + GET param); --panic
  --plan peeks the 1-step plan.
- Resume: --resume reloads plan + step index from session.json; --resume
  --panic finishes with one more step; the web demo keeps a session id's state
  so resume works there too, and a paused result page carries a one-click resume
  anchor that refills the form with the stored session id.
- Focus minutes: the summary counts banked + running focus time from the
  session timer; a win line prints when every step landed (english +
  hinglish).
- Eval harness: 13 scripted scenarios (panic mode, panic resume and the CLI --plan --panic path included), score 13/13, provider pinned to the mock.
- Demo: CLI (`python -m agent "goal"`), minimal web demo (result page shows focus
  minutes when the timer ran), docs/demo.gif captured from the live code by
  capture_demo.py.
- Tests: 53 passing; one-command smoke: sh scripts/smoke.sh (CLI goal + webdemo GET/POST roundtrip on a throwaway port); keyless by default (zero keys, zero network).
- Sarvam swap-ready: sarvam_provider.py behind the Provider interface; flip with
  SARVAM_PROVIDER=sarvam; any failure falls back to the mock; key never logged.

Owner-gated before submitting:

1. Create github.com/xapqrt/stop-procrastinating and push (asked 11:45 IST
   Dec 25; per-item yes pending).
2. SARVAM_API_KEY into the vault, then a 0600 .env in the repo root.
3. One Rs0.50-capped smoke call with the provider flipped.
4. Live CLI run for the submission demo.
5. The submission itself goes through the hackathon form (owner action).
