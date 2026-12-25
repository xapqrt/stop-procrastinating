"""Eval harness: 13 scripted procrastination scenarios through Session.

Grade per scenario = 1 when every check passes; the gate is >= 11/13 before
the Sarvam provider swap. Covers fresh runs, seeded mid-run failures, panic
mode (one 2-minute step) and panic-resume (finish the next step after a
paused session). Results land in evals_results.json.
"""

import contextlib
import io
import json
import os
import shutil
import tempfile

from agent import Session
from agent import main as agent_main
from provider import MockProvider

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_REPLANS = 3
GATE = 11


def _plan_checks(sc):
    plan = MockProvider().plan(sc["goal"])
    first = plan["steps"][0]
    return plan["source"] == sc["expect_source"] and first["min"] == 2 and first.get("shrink") is True


def _step_tools(s):
    return [e["tool"] for e in s.log if e.get("event") == "step" and e.get("ok")]


def _plans(s):
    return [e for e in s.log if e.get("event") == "plan"]


def _timer_running(state_dir):
    tp = os.path.join(state_dir, "timer.json")
    if not os.path.exists(tp):
        return False
    with open(tp) as f:
        return bool(json.load(f).get("running"))


def _run(sc, state_dir):
    # Provider pinned to the mock on purpose: evals grade the deterministic
    # playbook; the SARVAM_PROVIDER flip applies to the CLI and web demo only.
    if sc.get("cli_plan"):
        # CLI --plan --panic path: one-step plan JSON via agent.main,
        # captured stdout, no Session run at all.
        buf = io.StringIO()
        old = os.environ.get("SARVAM_PROVIDER")
        os.environ["SARVAM_PROVIDER"] = "mock"
        try:
            with contextlib.redirect_stdout(buf):
                rc = agent_main(["--plan", "--panic", sc["goal"]])
        finally:
            if old is None:
                os.environ.pop("SARVAM_PROVIDER", None)
            else:
                os.environ["SARVAM_PROVIDER"] = old
        return None, [{"status": "done", "cli_rc": rc, "cli": json.loads(buf.getvalue())}]
    if sc.get("panic") and sc.get("resume"):
        # Phase 1: a plain session paused a few steps in (session.json saved).
        s1 = Session(sc["goal"], provider=MockProvider(), state_dir=state_dir,
                     max_replans=MAX_REPLANS)
        for _ in range(sc.get("pause_after", 2)):
            s1.turn()
        # Phase 2: resume + panic collapses to the next single step.
        s = Session(sc["goal"], provider=MockProvider(), state_dir=state_dir,
                    max_replans=MAX_REPLANS, panic=True, resume=True)
        return s, s.run()
    if sc.get("panic"):
        s = Session(sc["goal"], provider=MockProvider(), state_dir=state_dir,
                    max_replans=MAX_REPLANS, panic=True)
        return s, s.run()
    s = Session(sc["goal"], provider=MockProvider(), state_dir=state_dir, max_replans=MAX_REPLANS)
    if sc.get("inject_failure_at") is None:
        return s, s.run()
    plan = s.provider.plan(sc["goal"])
    s.tasks = plan["steps"]
    idx = sc["inject_failure_at"]
    s.tasks[idx] = dict(s.tasks[idx], tool="no_such_tool", args={})
    return s, s.run()


def grade(sc, s, results):
    if sc.get("cli_plan"):
        out = results[0]["cli"]
        return {
            "one_step": len(out.get("steps", [])) == 1,
            "panic_marker": out.get("source", "").endswith("(panic)"),
            "exit_zero": results[0]["cli_rc"] == 0,
        }
    checks = {"plan": _plan_checks(sc)}
    if sc.get("panic") and sc.get("resume"):
        summary = results[-1].get("summary", {})
        plans = _plans(s)
        whole = sc.get("pause_after", 2) + 1
        checks.update({
            "resumed": bool(plans) and plans[0].get("resume") is True and plans[0].get("panic") is True,
            "source_kept": bool(plans) and plans[0].get("source") == sc["expect_source"],
            "done": results[-1]["status"] == "done",
            "single_step": summary.get("of") == whole and summary.get("steps_done") == whole,
            "tool_sequence": _step_tools(s) == sc["expect_tools"],
        })
    elif sc.get("panic"):
        summary = results[-1].get("summary", {})
        plans = _plans(s)
        checks.update({
            "panic_plan": bool(plans) and plans[0].get("panic") is True
            and plans[0].get("resume") is False and plans[0].get("steps") == 1,
            "done": results[-1]["status"] == "done",
            "single_step": summary.get("of") == 1 and summary.get("steps_done") == 1,
            "tool_sequence": _step_tools(s) == sc["expect_tools"],
            "timer_running": _timer_running(s.state_dir),
            # step-39: the result page and the demo GIF render minutes_focused;
            # lock that the panic run's summarize exposes it.
            "minutes_focused_key": "minutes_focused" in summary,
        })
    elif sc.get("inject_failure_at") is None:
        summary = results[-1].get("summary", {})
        checks["done"] = results[-1]["status"] == "done"
        checks["summary_complete"] = summary.get("steps_done") == summary.get("of") and summary.get("of", 0) > 0
        checks["tool_sequence"] = _step_tools(s) == sc["expect_tools"]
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

