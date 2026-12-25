# Stop Procrastinating - Sarvam Year-End Hackathon build plan
Event: Dec 25-30, 2026 (kickoff Dec 25). Pivot item 1, Vivaan via Muse Dec 23 ~21:55 IST.
Constraint: task-doing agent. All work local on fo-work until the Indus platform login
(Vivaan owner-gated) lands; API key vault-only, never chat/logs; zero spend, no card.

## Task breakdown (draft)
1. Scaffold (this fire): repo layout + this plan. DONE.
2. build_plan.md: agent-loop design + mock-provider plan (see below).
3. Core agent loop (Python, stdlib-first): goal intake -> task decomposition ->
   step executor with a replan-on-failure check -> session log.
4. Tool surface (mock first): notes, timer/pomo, streak tracker, web stub.
5. Sarvam API integration (AFTER owner-gated key): swap mock provider -> real
   Sarvam calls behind one provider interface; Rs0.50-cap smoke is owner-gated.
6. Eval harness: 10 scripted procrastination scenarios, mock-provider graded.
7. Demo: CLI + minimal web UI; README with quickstart.

## Agent-loop design (mock-provider plan)
- Provider interface: plan() / act() / reflect(); mock returns canned chains from
  a JSON playbook so every test is deterministic and free.
- Loop: parse goal -> decompose into <=5 tasks -> execute one task per turn ->
  verify (did the artifact exist / did the step complete) -> replan on failure
  (max 3 replans) -> summarize.
- Procrastination angle: the agent pings, shrinks tasks to a 2-minute first
  step, and tracks streaks; demo narrative for the hackathon submission.
