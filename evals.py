"""Eval harness: 10 scripted procrastination scenarios through Session.

Grade per scenario = 1 when every check passes; the gate is >= 8/10 before
the Sarvam provider swap. Results land in evals_results.json.
"""

import json
import os
import shutil
import tempfile

from agent import Session
from provider import MockProvider

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_REPLANS = 3
GATE = 8


def _plan_checks(sc):
    plan = MockProvider().plan(sc["goal"])
    first = plan["steps"][0]
    return plan["source"] == sc["expect_source"] and first["min"] == 2 and first.get("shrink") is True


def _run(sc, state_dir):
    # Provider pinned to the mock on purpose: evals grade the deterministic
    # playbook; the SARVAM_PROVIDER flip applies to the CLI and web demo only.
    s = Session(sc["goal"], provider=MockProvider(), state_dir=state_dir, max_replans=MAX_REPLANS)
    if sc.get("inject_failure_at") is None:
        return s, s.run()
    plan = s.provider.plan(sc["goal"])
    s.tasks = plan["steps"]
    idx = sc["inject_failure_at"]
    s.tasks[idx] = dict(s.tasks[idx], tool="no_such_tool", args={})
    return s, s.run()


def grade(sc, s, results):
    checks = {"plan": _plan_checks(sc)}
    if sc.get("inject_failure_at") is None:
        summary = results[-1].get("summary", {})
        checks["done"] = results[-1]["status"] == "done"
        checks["summary_complete"] = summary.get("steps_done") == summary.get("of") and summary.get("of", 0) > 0
        actual = [e["tool"] for e in s.log if e.get("event") == "step" and e.get("ok")]
        checks["tool_sequence"] = actual == sc["expect_tools"]
    else:
        replans = [r for r in results if r.get("status") == "replan"]
        checks["ask_user"] = results[-1]["status"] == "ask_user"
        checks["replans"] = len(replans) == MAX_REPLANS
        checks["prefix_done"] = s.step_idx == sc["inject_failure_at"]
    return checks


def main():
    with open(os.path.join(HERE, "scenarios.json")) as f:
        scenarios = json.load(f)
    tmp = tempfile.mkdtemp()
    rows = []
    try:
        for sc in scenarios:
            s, results = _run(sc, os.path.join(tmp, sc["name"]))
            checks = grade(sc, s, results)
            rows.append({"name": sc["name"], "goal": sc["goal"], "checks": checks,
                         "pass": all(checks.values()), "final_status": results[-1]["status"]})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    score = sum(1 for r in rows if r["pass"])
    out = {"score": score, "of": len(rows), "gate": GATE, "gate_pass": score >= GATE, "scenarios": rows}
    with open(os.path.join(HERE, "evals_results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps({"score": score, "of": len(rows), "gate_pass": out["gate_pass"]}))
    for r in rows:
        print(r["name"], "PASS" if r["pass"] else "FAIL", r["final_status"], r["checks"])
    return 0 if out["gate_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
