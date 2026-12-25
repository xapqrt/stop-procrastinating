import json
import threading
import unittest
from http.server import HTTPServer
from urllib.request import Request, urlopen

from webdemo import Demo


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


if __name__ == "__main__":
    unittest.main()
