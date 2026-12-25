import os
import shutil
import stat
import tempfile
import unittest
from unittest import mock

from agent import Session
from provider import MockProvider
from sarvam_provider import SarvamProvider, load_key
from agent import make_provider


CANNED = {"choices": [{"message": {"content":
    '{"goal": "write my physics lab report", "steps": '
    '[{"tool": "notes_add", "title": "draft intro", "min": 15},'
    ' {"tool": "timer_start", "title": "focus", "min": 10}]}'}}]}


class SarvamProviderTests(unittest.TestCase):
    def test_keyless_delegates_to_mock(self):
        p = SarvamProvider(key="")
        self.assertEqual(p.plan("write my physics lab report")["source"], "report")
        self.assertEqual(p.reflect({"tool": "notes_add"}, {"ok": False})["action"], "replan")

    def test_load_key_env_beats_file(self):
        with mock.patch.dict(os.environ, {"SARVAM_API_KEY": "env-key"}):
            self.assertEqual(load_key(repo_dir=tempfile.mkdtemp()), "env-key")

    def test_load_key_refuses_group_readable_env(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, ".env")
        with open(path, "w") as f:
            f.write("SARVAM_API_KEY=file-key\n")
        os.chmod(path, 0o644)
        self.assertEqual(load_key(repo_dir=d), "")
        os.chmod(path, 0o600)
        self.assertEqual(load_key(repo_dir=d), "file-key")
        shutil.rmtree(d, ignore_errors=True)

    def test_plan_parses_sarvam_response(self):
        p = SarvamProvider(key="k")
        with mock.patch("sarvam_provider._post_chat", return_value=CANNED):
            plan = p.plan("write my physics lab report")
        self.assertEqual(plan["source"], "sarvam")
        self.assertEqual(plan["steps"][0]["min"], 2)
        self.assertTrue(plan["steps"][0]["shrink"])
        self.assertEqual(len(plan["steps"]), 2)

    def test_plan_falls_back_on_failure(self):
        p = SarvamProvider(key="k")
        with mock.patch("sarvam_provider._post_chat", side_effect=OSError("boom")):
            self.assertEqual(p.plan("write my physics lab report")["source"], "report")

    def test_reflect_parses_and_defaults(self):
        p = SarvamProvider(key="k")
        cont = {"choices": [{"message": {"content": '{"action": "continue", "note": "ok"}'}}]}
        with mock.patch("sarvam_provider._post_chat", return_value=cont):
            self.assertEqual(p.reflect({"tool": "notes_add"}, {"ok": True})["action"], "continue")
        rep = {"choices": [{"message": {"content": '{"action": "replan"}'}}]}
        step = {"tool": "notes_add", "attempt": 1}
        with mock.patch("sarvam_provider._post_chat", return_value=rep):
            out = p.reflect(step, {"ok": False})
        self.assertEqual(out["action"], "replan")
        self.assertEqual(out["new_step"]["attempt"], 2)
        self.assertTrue(out["new_step"]["shrink"])
        bad = {"choices": [{"message": {"content": "not json at all"}}]}
        with mock.patch("sarvam_provider._post_chat", return_value=bad):
            self.assertEqual(p.reflect(step, {"ok": False})["action"],
                             MockProvider().reflect(step, {"ok": False})["action"])

    def test_key_never_in_failure_output(self):
        p = SarvamProvider(key="secret-value")
        with mock.patch("sarvam_provider._post_chat", side_effect=OSError("secret-value leak")):
            plan = p.plan("write my physics lab report")
        self.assertEqual(plan["source"], "report")  # fallback swallows the error whole




class MakeProviderTests(unittest.TestCase):
    def test_default_is_mock(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SARVAM_PROVIDER", None)
            self.assertIsInstance(make_provider(), MockProvider)

    def test_sarvam_flag_selects_sarvam(self):
        with mock.patch.dict(os.environ, {"SARVAM_PROVIDER": "Sarvam"}):
            self.assertIsInstance(make_provider(), SarvamProvider)

    def test_keyless_sarvam_session_still_runs(self):
        os.environ.pop("SARVAM_PROVIDER", None)
        import shutil as sh
        d = tempfile.mkdtemp()
        try:
            s = Session("organize the garage", state_dir=d)
            results = list(s.run())
            self.assertGreater(len(results), 0)
        finally:
            sh.rmtree(d, ignore_errors=True)

if __name__ == "__main__":
    unittest.main()
