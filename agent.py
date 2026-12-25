"""Task-doing agent loop: plan, act, verify, replan (max 3), then ask the user.

Every plan starts with a 2-minute first step; failed steps shrink further
before the loop hands the decision back to the user.
"""

import json
import os
import sys
import time

from provider import MockProvider, Provider
from tools import TOOLS


def make_provider():
    """Provider selection. Default stays the deterministic mock; exporting
    SARVAM_PROVIDER=sarvam switches CLI, web demo and evals to SarvamProvider
    (which itself falls back to the mock whenever no key is configured)."""
    name = os.environ.get("SARVAM_PROVIDER", "mock").strip().lower()
    if name == "sarvam":
        from sarvam_provider import SarvamProvider
        return SarvamProvider()
    return MockProvider()



class Session:
    def __init__(self, goal, provider=None, state_dir=None, max_replans=3, panic=False,
                 resume=False):
        self.goal = goal
        self.panic = panic
        self.resume = resume
        self.provider = provider or make_provider()
        self.state_dir = state_dir or os.environ.get("AGENT_STATE", os.path.expanduser("~/.agent_state"))
        os.makedirs(self.state_dir, exist_ok=True)
        self.tasks = []
        self.step_idx = 0
        self.max_replans = max_replans
        self.log = []
        self.results = []

    def turn(self):
        if not self.tasks:
            self._load_or_plan()
            if self.panic:
                if self.resumed:
                    self.tasks = self.tasks[:self.step_idx + 1]
                else:
                    self.tasks = self.tasks[:1]
                TOOLS["timer_start"](self.state_dir)
            self.log.append({"event": "plan", "source": self.plan_source, "steps": len(self.tasks),
                             "panic": self.panic, "resume": self.resumed})
        if self.step_idx >= len(self.tasks):
            summary = self.summarize()
            self.log.append({"event": "done", "summary": summary})
            return {"status": "done", "summary": summary}
        step = self.tasks[self.step_idx]
        outcome = self._act(step)
        verdict = self.provider.reflect(step, outcome)
        attempt = step.get("attempt", 0)
        self.log.append({"event": "step", "idx": self.step_idx, "tool": step.get("tool"),
                         "ok": outcome["ok"], "verdict": verdict["action"], "attempt": attempt})
        if outcome["ok"]:
            self.step_idx += 1
            self._save()
            return {"status": "step_done", "step": self.step_idx, "of": len(self.tasks), "tool": step.get("tool")}
        if verdict["action"] == "replan" and attempt < self.max_replans:
            self.tasks[self.step_idx] = verdict["new_step"]
            return {"status": "replan", "attempt": attempt + 1, "note": verdict.get("note", "")}
        self.log.append({"event": "ask_user", "idx": self.step_idx})
        self._save()
        return {"status": "ask_user", "step": self.step_idx, "note": verdict.get("note", "stuck"),
                "error": outcome.get("error")}

    def _session_path(self):
        return os.path.join(self.state_dir, "session.json")

    def _load_or_plan(self):
        """Fresh plan, or resume tasks+idx from session.json when --resume asks."""
        if self.resume and os.path.exists(self._session_path()):
            with open(self._session_path()) as f:
                data = json.load(f)
            self.tasks = data.get("tasks", [])
            self.step_idx = data.get("idx", 0)
            self.resumed = True
            self.plan_source = data.get("source", "resumed")
            return
        plan = self.provider.plan(self.goal)
        self.tasks = plan["steps"]
        self.plan_source = plan["source"]
        self.resumed = False

    def _save(self):
        data = {"goal": self.goal, "tasks": self.tasks, "idx": self.step_idx,
                "panic": self.panic, "source": getattr(self, "plan_source", "")}
        with open(self._session_path(), "w") as f:
            json.dump(data, f, indent=2)

    def _act(self, step):
        tool = TOOLS.get(step.get("tool"))
        if tool is None:
            return {"ok": False, "error": "unknown tool " + str(step.get("tool"))}
        try:
            result = tool(self.state_dir, **step.get("args", {}))
            return {"ok": True, "result": result}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def run(self, max_turns=40):
        self.results = []
        for _ in range(max_turns):
            r = self.turn()
            self.results.append(r)
            if r["status"] in ("done", "ask_user"):
                break
        return self.results

    def summarize(self):
        streak = TOOLS["streak_get"](self.state_dir)
        minutes = 0
        tp = os.path.join(self.state_dir, "timer.json")
        if os.path.exists(tp):
            with open(tp) as f:
                timer = json.load(f)
            seconds = timer.get("focus_seconds", 0)
            if timer.get("running") and timer.get("started"):
                seconds += max(0, time.time() - timer["started"])
            minutes = max(0, int(seconds // 60))
        return {"goal": self.goal, "steps_done": self.step_idx, "of": len(self.tasks),
                "streak": streak.get("count", 0), "turns": len(self.log),
                "minutes_focused": minutes}


def format_summary(summary, hinglish=False):
    "Human-readable finish block: steps, streak, goal."
    lines = [
        "",
        "done: %d/%d steps" % (summary["steps_done"], summary["of"]),
        "streak: %d day%s" % (summary["streak"], "" if summary["streak"] == 1 else "s"),
        "goal: %s" % summary["goal"],
    ]
    if hinglish:
        lines[1] = "ho gaya: %d/%d steps" % (summary["steps_done"], summary["of"])
        lines[2] = "streak: %d din" % summary["streak"]
    if summary.get("of") and summary.get("steps_done") == summary["of"]:
        lines.append("shabaash, poora plan khatam" if hinglish
                     else "nice, that's the whole plan done")
    if summary.get("minutes_focused"):
        lines.append("focus: %d min%s on the clock"
                     % (summary["minutes_focused"], " (min)" if hinglish else ""))
    return chr(10).join(lines)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    hinglish = "--hinglish" in argv
    panic = "--panic" in argv
    resume = "--resume" in argv
    argv = [a for a in argv if a not in ("--hinglish", "--panic", "--resume")]
    goal = " ".join(argv) or "write my physics lab report"
    if argv and argv[0] == "--plan":
        goal = " ".join(argv[1:]) or goal
        plan = make_provider().plan(goal)
        if panic:
            plan = {"steps": plan["steps"][:1], "source": plan["source"] + " (panic)"}
        print(json.dumps(plan, indent=2, sort_keys=True))
        return 0
    if panic:
        print("PANIC MODE: one 2-minute step, the timer is running. Start it now.", file=sys.stderr)
    session = Session(goal, panic=panic, resume=resume)
    for r in session.run():
        print(json.dumps(r, sort_keys=True))
    print(json.dumps(session.summarize(), sort_keys=True))
    print(format_summary(session.summarize(), hinglish=hinglish))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
