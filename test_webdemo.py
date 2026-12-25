import json
import os
import shutil
import tempfile
import threading
import unittest
from unittest import mock
from http.server import HTTPServer
from urllib.request import Request, urlopen

from agent import Session
from provider import MockProvider, Provider
from webdemo import Demo, error_page, render_result, run_session


def _url(server, path):
    host, port = server.server_address
    return "http://127.0.0.1:%d%s" % (port, path)


class WebDemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Demo)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_serves_the_form_page(self):
        with urlopen(_url(self.server, "/")) as r:
            body = r.read().decode("utf-8")
        self.assertIn("stop-procrastinating", body)
        self.assertIn("action=" + chr(34) + "/run" + chr(34), body)

    def test_run_returns_turns_and_summary(self):
        data = "goal=revise chapter 4 for the exam".encode("utf-8")
        req = Request(_url(self.server, "/run"), data=data, method="POST")
        with urlopen(req) as r:
            out = json.load(r)
        self.assertEqual(out["summary"]["of"], out["summary"]["steps_done"])
        self.assertTrue(out["turns"])
        self.assertEqual(out["turns"][-1]["status"], "done")

    def test_empty_goal_is_400(self):
        data = "goal=".encode("utf-8")
        req = Request(_url(self.server, "/run"), data=data, method="POST")
        with self.assertRaises(Exception) as ctx:
            urlopen(req)
        self.assertIn("400", str(ctx.exception))

    def test_unknown_path_is_404(self):
        req = Request(_url(self.server, "/nope"), data=b"", method="POST")
        with self.assertRaises(Exception) as ctx:
            urlopen(req)
        self.assertIn("404", str(ctx.exception))



class _Boom(Provider):
    def plan(self, goal):
        raise RuntimeError("<script>alert(1)</script> broke")

    def reflect(self, step, outcome):
        raise RuntimeError("nope")


class WebdemoErrorTests(unittest.TestCase):
    def test_run_session_ok(self):
        d = tempfile.mkdtemp()
        try:
            s = run_session("organize the garage", d)
            self.assertGreater(len(s.results), 0)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_run_session_raises_on_bad_provider(self):
        d = tempfile.mkdtemp()
        try:
            with self.assertRaises(RuntimeError):
                run_session("write my physics lab report", d, provider=_Boom())
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_error_page_escapes(self):
        page = error_page("write <script>x</script>", RuntimeError("<b>boom</b>"))
        self.assertNotIn("<script>", page)
        self.assertNotIn("<b>boom</b>", page)
        self.assertIn("&lt;b&gt;boom&lt;/b&gt;", page)



class WebdemoPanicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Demo)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_post_panic_runs_one_step(self):
        data = "goal=revise chapter 4&panic=1".encode("utf-8")
        req = Request(_url(self.server, "/run"), data=data, method="POST")
        with urlopen(req) as r:
            out = json.load(r)
        self.assertEqual(out["summary"]["of"], 1)
        self.assertEqual(out["summary"]["steps_done"], 1)

    def test_get_panic_page_mentions_panic(self):
        with urlopen(_url(self.server, "/run?goal=revise%20chapter%204&panic=1")) as r:
            body = r.read().decode("utf-8")
        self.assertIn("panic mode", body)



    def test_result_page_shows_focus_minutes(self):
        with urlopen(_url(self.server, "/run?goal=revise%20chapter%204&panic=1")) as r:
            body = r.read().decode("utf-8")
        self.assertIn("min focused", body)
        with urlopen(_url(self.server, "/run?goal=organize%20the%20garage&sid=nofocus29")) as r:
            body2 = r.read().decode("utf-8")
        self.assertNotIn("min focused", body2)
        shutil.rmtree(os.path.join(tempfile.gettempdir(), "sp-demo-nofocus29"), ignore_errors=True)


class SessionIdTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Demo)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_form_has_session_fields(self):
        with urlopen(_url(self.server, "/")) as r:
            body = r.read().decode("utf-8")
        self.assertIn('name="sid"', body)
        self.assertIn('name="resume"', body)

    def test_sid_persists_state_dir(self):
        data = "goal=revise chapter 4&sid=testsess1".encode("utf-8")
        req = Request(_url(self.server, "/run"), data=data, method="POST")
        with urlopen(req) as r:
            out = json.load(r)
        self.assertEqual(out["session_id"], "testsess1")
        state = os.path.join(tempfile.gettempdir(), "sp-demo-testsess1")
        self.assertTrue(os.path.exists(os.path.join(state, "session.json")))
        shutil.rmtree(state, ignore_errors=True)

    def test_resume_finishes_a_paused_session(self):
        # step-40: the webdemo surface must finish a PARTIAL session the way the
        # CLI does: pre-pause via the Session API, then resume through the form.
        state = os.path.join(tempfile.gettempdir(), "sp-demo-testsess3")
        shutil.rmtree(state, ignore_errors=True)
        try:
            s1 = Session("write my physics lab report", provider=MockProvider(), state_dir=state)
            for _ in range(2):
                s1.turn()
            data = "goal=write my physics lab report&sid=testsess3&resume=1".encode("utf-8")
            req = Request(_url(self.server, "/run"), data=data, method="POST")
            with urlopen(req) as r:
                out = json.load(r)
            self.assertEqual(out["session_id"], "testsess3")
            self.assertEqual(out["turns"][-1]["status"], "done")
            self.assertEqual(out["summary"]["steps_done"], out["summary"]["of"])
        finally:
            shutil.rmtree(state, ignore_errors=True)

    def test_paused_result_offers_one_click_resume(self):
        state = os.path.join(tempfile.gettempdir(), "sp-demo-testsess4")
        shutil.rmtree(state, ignore_errors=True)
        try:
            s1 = Session("write my physics lab report", provider=MockProvider(), state_dir=state)
            for _ in range(2):
                s1.turn()
            page = render_result("write my physics lab report", s1, sid="testsess4")
            self.assertIn("/run?goal=write%20my%20physics%20lab%20report&amp;sid=testsess4&amp;resume=1", page)
            self.assertIn("resume that session", page)
            # clicking the anchor through the demo server finishes the paused session
            with urlopen(_url(self.server, "/run?goal=write%20my%20physics%20lab%20report&sid=testsess4&resume=1")) as r:
                body = r.read().decode("utf-8")
            self.assertIn("all steps done", body)
        finally:
            shutil.rmtree(state, ignore_errors=True)

    def test_resume_with_sid_continues(self):
        data = "goal=revise chapter 4&sid=testsess2&resume=1".encode("utf-8")
        req = Request(_url(self.server, "/run"), data=data, method="POST")
        with urlopen(req) as r:
            out = json.load(r)
        self.assertEqual(out["session_id"], "testsess2")
        self.assertEqual(out["turns"][-1]["status"], "done")
        shutil.rmtree(os.path.join(tempfile.gettempdir(), "sp-demo-testsess2"), ignore_errors=True)


if __name__ == "__main__":



    unittest.main()
