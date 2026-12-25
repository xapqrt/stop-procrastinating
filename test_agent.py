import contextlib
import io
import json
import time
import os
import shutil
import tempfile
import unittest
from unittest import mock

from agent import Session, format_summary, main

from agent import Session
from provider import MockProvider
from tools import TOOLS


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_plan_shrinks_first_step_to_two_minutes(self):
        plan = MockProvider().plan("write my physics lab report")
        self.assertEqual(plan["steps"][0]["min"], 2)
        self.assertTrue(plan["steps"][0]["shrink"])
        self.assertEqual(plan["source"], "report")

    def test_generic_fallback(self):
        plan = MockProvider().plan("organize the garage")
        self.assertEqual(plan["source"], "generic")

    def test_session_completes_a_scenario(self):
        s = Session("write my physics lab report", state_dir=self.dir)
        results = s.run()
        self.assertEqual(results[-1]["status"], "done")
        self.assertEqual(s.step_idx, len(s.tasks))
        for name in ("plan.json", "notes.json", "timer.json"):
            self.assertTrue(os.path.exists(os.path.join(self.dir, name)), name)
        self.assertEqual(TOOLS["streak_get"](self.dir)["count"], 1)
        summary = results[-1]["summary"]
        self.assertEqual(summary["steps_done"], summary["of"])

    def test_seeded_failure_replans_then_asks_user(self):
        s = Session("x", provider=MockProvider(), state_dir=self.dir)
        s.tasks = [{"tool": "no_such_tool", "args": {}, "min": 2}]
        results = s.run()
        self.assertEqual(results[-1]["status"], "ask_user")
        replans = [r for r in results if r["status"] == "replan"]
        self.assertEqual(len(replans), s.max_replans)

    def test_streak_once_per_day(self):
        first = TOOLS["streak_increment"](self.dir)
        second = TOOLS["streak_increment"](self.dir)
        self.assertEqual(first["count"], 1)
        self.assertEqual(second["count"], 1)

    def test_timer_roundtrip(self):
        TOOLS["timer_start"](self.dir)
        r = TOOLS["timer_stop"](self.dir)
        self.assertEqual(r["sessions"], 1)



class PanicTests(unittest.TestCase):
    def _fresh_dir(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return d

    def test_panic_session_collapses_to_one_step(self):
        s = Session("write my physics lab report", provider=MockProvider(),
                    state_dir=self._fresh_dir(), panic=True)
        s.run()
        self.assertEqual(s.summarize()["of"], 1)
        self.assertEqual(s.summarize()["steps_done"], 1)

    def test_panic_off_keeps_full_plan(self):
        s = Session("write my physics lab report", provider=MockProvider(),
                    state_dir=self._fresh_dir())
        s.run()
        self.assertGreater(s.summarize()["of"], 1)

    def test_panic_plan_flag_prints_one_step(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            main(["--panic", "--plan", "revise chapter 4"])
        plan = json.loads(buf.getvalue())
        self.assertEqual(len(plan["steps"]), 1)
        self.assertIn("panic", plan["source"])

    def test_panic_starts_the_timer(self):
        d = self._fresh_dir()
        s = Session("write my physics lab report", provider=MockProvider(), state_dir=d, panic=True)
        s.run()
        timer = json.load(open(os.path.join(d, "timer.json")))
        self.assertTrue(timer.get("running") or timer.get("start"))



class ResumeTests(unittest.TestCase):
    def _dir(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return d

    def _first_run(self, d):
        s = Session("write my physics lab report", provider=MockProvider(), state_dir=d)
        s.run()
        return s

    def _read_state(self, d):
        with open(os.path.join(d, "session.json")) as f:
            return json.load(f)

    def test_progress_persisted_after_run(self):
        d = self._dir()
        self._first_run(d)
        data = self._read_state(d)
        self.assertEqual(data["idx"], data["source"] and len(data["tasks"]))
        self.assertEqual(data["goal"], "write my physics lab report")

    def test_resume_picks_up_mid_plan(self):
        d = self._dir()
        self._first_run(d)
        data = self._read_state(d)
        data["idx"] = 2
        with open(os.path.join(d, "session.json"), "w") as f:
            json.dump(data, f)
        s = Session("write my physics lab report", provider=MockProvider(), state_dir=d, resume=True)
        s.run()
        summ = s.summarize()
        self.assertEqual(summ["steps_done"], len(data["tasks"]))
        self.assertTrue(any(e["event"] == "plan" and e.get("resume") for e in s.log))

    def test_resume_without_state_plans_fresh(self):
        d = self._dir()
        s = Session("write my physics lab report", provider=MockProvider(), state_dir=d, resume=True)
        s.run()
        self.assertFalse(any(e["event"] == "resume" for e in s.log))
        self.assertGreater(s.summarize()["of"], 1)

    def test_resume_cli_flag(self):
        d = self._dir()
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"AGENT_STATE": d}):
            with contextlib.redirect_stdout(buf):
                main(["--resume", "write my physics lab report"])
        lines = [l for l in buf.getvalue().strip().splitlines() if l.strip()]
        summary = None
        for l in reversed(lines):
            if l.startswith("{"):
                summary = json.loads(l)
                break
        self.assertIsNotNone(summary, "no JSON summary line in CLI output")
        self.assertEqual(summary["steps_done"], summary["of"])



class FocusMinutesTests(unittest.TestCase):
    def _dir(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return d

    def test_summary_without_timer_reports_zero(self):
        s = Session("write my physics lab report", provider=MockProvider(), state_dir=self._dir())
        s.run()
        self.assertEqual(s.summarize()["minutes_focused"], 0)

    def test_running_timer_counts_focus_minutes(self):
        d = self._dir()
        s = Session("write my physics lab report", provider=MockProvider(), state_dir=d)
        with open(os.path.join(d, "timer.json"), "w") as f:
            json.dump({"running": True, "started": time.time() - 600, "sessions": 0}, f)
        self.assertEqual(s.summarize()["minutes_focused"], 10)

    def test_format_summary_shows_focus_line(self):
        summary = {"steps_done": 1, "of": 1, "streak": 2, "goal": "g", "minutes_focused": 12}
        block = format_summary(summary)
        self.assertIn("focus: 12 min on the clock", block)
        zero = format_summary({"steps_done": 1, "of": 1, "streak": 2, "goal": "g"})
        self.assertNotIn("focus:", zero)



class WinLineTests(unittest.TestCase):
    def test_win_line_only_when_plan_complete(self):
        full = format_summary({"steps_done": 3, "of": 3, "streak": 1, "goal": "g"})
        self.assertIn("nice, that's the whole plan done", full)
        partial = format_summary({"steps_done": 2, "of": 3, "streak": 1, "goal": "g"})
        self.assertNotIn("whole plan", partial)
        empty = format_summary({"steps_done": 0, "of": 0, "streak": 1, "goal": "g"})
        self.assertNotIn("whole plan", empty)

    def test_win_line_hinglish(self):
        full = format_summary({"steps_done": 3, "of": 3, "streak": 1, "goal": "g"}, hinglish=True)
        self.assertIn("shabaash, poora plan khatam", full)



class BankedFocusTests(unittest.TestCase):
    def _dir(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        return d

    def test_stop_banks_focus_seconds(self):
        d = self._dir()
        with open(os.path.join(d, "timer.json"), "w") as f:
            json.dump({"running": True, "started": time.time() - 600, "sessions": 0}, f)
        r = TOOLS["timer_stop"](d)
        self.assertEqual(r["sessions"], 1)
        s = json.load(open(os.path.join(d, "timer.json")))
        self.assertGreaterEqual(s["focus_seconds"], 599)
        self.assertFalse(s["running"])

    def test_double_start_keeps_first_started(self):
        d = self._dir()
        with open(os.path.join(d, "timer.json"), "w") as f:
            json.dump({"running": True, "started": time.time() - 600, "sessions": 0}, f)
        TOOLS["timer_start"](d)
        s = json.load(open(os.path.join(d, "timer.json")))
        self.assertLessEqual(time.time() - s["started"], 601)

    def test_summary_uses_banked_seconds(self):
        d = self._dir()
        s = Session("write my physics lab report", provider=MockProvider(), state_dir=d)
        with open(os.path.join(d, "timer.json"), "w") as f:
            json.dump({"running": True, "started": time.time() - 120,
                       "sessions": 1, "focus_seconds": 300}, f)
        self.assertEqual(s.summarize()["minutes_focused"], 7)



class ResumePanicTests(unittest.TestCase):
    def test_resume_with_panic_finishes_in_one_step(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        s1 = Session("write my physics lab report", provider=MockProvider(), state_dir=d)
        s1.turn()
        s1.turn()
        expected_of = s1.step_idx + 1
        self.assertGreater(expected_of, 0)
        s2 = Session("write my physics lab report", provider=MockProvider(),
                     state_dir=d, panic=True, resume=True)
        results = s2.run()
        self.assertEqual(results[-1]["status"], "done")
        summary = s2.summarize()
        self.assertEqual(summary["steps_done"], summary["of"])
        self.assertEqual(summary["of"], expected_of)
        timer = json.load(open(os.path.join(d, "timer.json")))
        self.assertTrue(timer.get("running"))


if __name__ == "__main__":






    unittest.main()
