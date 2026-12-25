"""Minimal web demo: stdlib http.server, one form page that runs Session.

GET /     -> the demo page
POST /run -> form field goal; runs Session with a fresh temp state dir and
returns one JSON object: {"turns": [...], "summary": {...}}
"""

import html
import json
import os
import shutil
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from agent import Session

PORT = int(os.environ.get("WEBDEMO_PORT", "8137"))


def run_session(goal, state_dir, provider=None, panic=False):
    """One Session run against a fresh temp state dir; shared by GET and POST."""
    s = Session(goal, provider=provider, state_dir=state_dir, panic=panic)
    s.run()
    return s


def error_page(goal, exc):
    """Friendly 500 page; the exception text is escaped, never a traceback."""
    return ("<!doctype html><html><body><h1>Run failed</h1>"
            "<p>Could not run the session for goal: " + html.escape(goal) + "</p>"
            "<p>" + html.escape(str(exc) or exc.__class__.__name__) + "</p>"
            "<p><a href='/'>try again</a></p></body></html>")

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>stop-procrastinating</title>
<style>body{font-family:system-ui;max-width:640px;margin:2rem auto;padding:0 1rem}
input{width:70%;padding:.5rem}button{padding:.5rem 1rem}
pre{background:#f4f4f4;padding:.5rem;white-space:pre-wrap}</style></head>
<body><h1>stop-procrastinating</h1>
<p>Give it a goal; it shrinks it to a 2-minute first step and runs the loop.</p>
<form method="post" action="/run">
<input name="goal" placeholder="write my physics lab report">
<label><input type="checkbox" name="panic" value="1" style="width:auto"> panic mode (one 2-minute step)</label>
<button>Run</button></form>
<pre id="out"></pre>
</body></html>"""


def render_result(goal, s):
    goal_esc = html.escape(str(goal), quote=True)
    rows = "".join(
        "<li><b>step %d of %d</b> %s &rarr; %s</li>" % (
            t["step"], t["of"], html.escape(str(t.get("tool", "")), quote=True),
            html.escape(str(t.get("status", "")), quote=True))
        for t in s.results if t.get("status") == "step_done")
    summ = s.summarize()
    prefix = "panic mode, " if getattr(s, "panic", False) else ""
    tail = prefix + "all steps done, streak %d" % summ.get("streak", 0)
    return PAGE_RESULT % (goal_esc, rows, summ.get("steps_done", 0), summ.get("of", 0), tail)


PAGE_RESULT = """<!doctype html><html><head><meta charset="utf-8"><title>stop-procrastinating</title>
<style>body{font-family:system-ui;max-width:640px;margin:2rem auto;padding:0 1rem}
pre{background:#f4f4f4;padding:.5rem;white-space:pre-wrap}</style></head>
<body><h1>stop-procrastinating</h1><p>goal: %s</p><ol>%s</ol>
<p>steps done: %d/%d (%s)</p><p><a href="/">&larr; another goal</a></p></body></html>"""


class Demo(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        qs = parse_qs(urlsplit(self.path).query)
        goal = (qs.get("goal") or [""])[0].strip()
        panic = (qs.get("panic") or [""])[0].strip().lower() in ("1", "on", "true")
        if urlsplit(self.path).path == "/run" and goal:
            state = tempfile.mkdtemp(prefix="sp-demo-")
            try:
                s = run_session(goal, state, panic=panic)
                self._send(200, render_result(goal, s), "text/html; charset=utf-8")
            except Exception as exc:
                self._send(500, error_page(goal, exc), "text/html; charset=utf-8")
            finally:
                shutil.rmtree(state, ignore_errors=True)
            return
        self._send(200, PAGE, "text/html; charset=utf-8")

    def do_POST(self):
        if self.path != "/run":
            self._send(404, json.dumps({"error": "not found"}), "application/json")
            return
        length = int(self.headers.get("Content-Length", "0"))
        form = parse_qs(self.rfile.read(length).decode("utf-8"))
        goal = (form.get("goal") or [""])[0].strip()
        panic = (form.get("panic") or [""])[0].strip().lower() in ("1", "on", "true")
        if not goal:
            self._send(400, json.dumps({"error": "goal is required"}), "application/json")
            return
        state = tempfile.mkdtemp(prefix="sp-demo-")
        try:
            s = run_session(goal, state, panic=panic)
            self._send(200, json.dumps({"turns": s.results, "summary": s.summarize()}, sort_keys=True),
                       "application/json")
        except Exception as exc:
            msg = "run failed: " + (str(exc) or exc.__class__.__name__)
            self._send(500, json.dumps({"error": msg}), "application/json")
        finally:
            shutil.rmtree(state, ignore_errors=True)

    def log_message(self, *args):
        pass


def main():
    server = HTTPServer(("127.0.0.1", PORT), Demo)
    print("listening on http://127.0.0.1:" + str(PORT), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
