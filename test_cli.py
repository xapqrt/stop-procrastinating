import io
import json
import unittest
from contextlib import redirect_stdout

from agent import format_summary, main


class CliTests(unittest.TestCase):
    def test_format_summary_shows_steps_and_streak(self):
        out = format_summary({"goal": "revise chapter 4", "steps_done": 4, "of": 4, "streak": 1, "turns": 5})
        self.assertIn("done: 4/4 steps", out)
        self.assertIn("streak: 1 day", out)
        self.assertIn("goal: revise chapter 4", out)

    def test_hinglish_summary_uses_hinglish_lines(self):
        out = format_summary({"goal": "revise chapter 4", "steps_done": 4, "of": 4, "streak": 1, "turns": 5}, hinglish=True)
        self.assertIn("ho gaya: 4/4 steps", out)
        self.assertIn("streak: 1 din", out)
        self.assertIn("goal: revise chapter 4", out)
        self.assertNotIn("done:", out)

    def test_hinglish_flag_renders_hinglish_finish(self):
        import os
        import shutil
        import tempfile
        state = tempfile.mkdtemp()
        old_state = os.environ.get("AGENT_STATE")
        os.environ["AGENT_STATE"] = state
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main(["--hinglish", "revise chapter 4"])
        finally:
            if old_state is None:
                os.environ.pop("AGENT_STATE", None)
            else:
                os.environ["AGENT_STATE"] = old_state
            shutil.rmtree(state, ignore_errors=True)
        self.assertEqual(code, 0)
        self.assertIn("ho gaya", buf.getvalue())
        self.assertIn("streak:", buf.getvalue())

    def test_plan_flag_prints_plan_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--plan", "revise chapter 4 for the exam"])
        self.assertEqual(code, 0)
        plan = json.loads(buf.getvalue())
        self.assertTrue(plan["steps"])
        self.assertGreaterEqual(len(plan["steps"]), 1)


if __name__ == "__main__":
    unittest.main()
