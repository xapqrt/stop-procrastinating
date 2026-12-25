"""SarvamProvider: swap-ready Sarvam chat provider behind the Provider interface.

Keyless by default: without SARVAM_API_KEY (env, or a 0600 .env written from
the vault) every call delegates to MockProvider, so the repo runs with zero
keys and zero network. With a key, plan/reflect go to Sarvam chat completions
(model sarvam-105b, POST /v2/chat/completions); any failure falls back to the
mock. The key is never logged, printed, or embedded in an error message.
"""

import json
import os
import urllib.error
import urllib.request

from provider import MockProvider, Provider

BASE_URL = "https://api.sarvam.ai"
CHAT_PATH = "/v2/chat/completions"
CHAT_MODEL = "sarvam-105b"
TIMEOUT_S = 10

PLAN_PROMPT = (
    "You shrink procrastination goals into steps a person can start right now. "
    'Reply with ONLY a JSON object: {"goal": <the goal>, "steps": [{"tool": '
    '"plan_add"|"notes_add"|"timer_start"|"timer_stop"|"streak_increment", '
    '"title": <short>, "min": <minutes 1-25>}]} with 3-6 steps. The FIRST step '
    "must be doable in 2 minutes."
)
REFLECT_PROMPT = (
    "You verify one step of a procrastination-beating plan. Input is JSON "
    '{"step": <step>, "outcome": <result>}. Reply with ONLY a JSON object: '
    '{"action": "continue"|"replan", "note": <short>}; replan when the step '
    "failed or was skipped."
)


def load_key(repo_dir=None):
    """SARVAM_API_KEY from env, else from a .env that only the owner can read."""
    key = os.environ.get("SARVAM_API_KEY", "")
    if key:
        return key
    base = repo_dir or os.path.dirname(os.path.abspath(__file__))
    env_path = os.path.join(base, ".env")
    try:
        if os.stat(env_path).st_mode & 0o077:
            return ""  # group/world-readable .env: refuse, key stays vault-only
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith("SARVAM_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        pass
    return ""


def _post_chat(messages, key):
    body = json.dumps({"model": CHAT_MODEL, "messages": messages}).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL + CHAT_PATH,
        data=body,
        method="POST",
        headers={
            "api-subscription-key": key,
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _content(resp):
    choices = resp.get("choices") or []
    if not choices:
        raise ValueError("no choices")
    return (choices[0].get("message") or {}).get("content", "")


def _parse_json_block(text):
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no json block")
    return json.loads(text[start : end + 1])


class SarvamProvider(Provider):
    def __init__(self, key=None, mock=None):
        self.key = key if key is not None else load_key()
        self.mock = mock or MockProvider()

    def plan(self, goal):
        if not self.key:
            return self.mock.plan(goal)
        try:
            data = _parse_json_block(
                _content(_post_chat([{"role": "system", "content": PLAN_PROMPT},
                                     {"role": "user", "content": goal}], self.key)))
            steps = data.get("steps")
            if not isinstance(steps, list) or not steps:
                raise ValueError("empty steps")
            if not all(isinstance(s, dict) and s.get("tool") for s in steps):
                raise ValueError("bad step shape")
            steps = [dict(s) for s in steps]
            steps[0]["min"] = 2  # the 2-minute shrink holds no matter what the model says
            steps[0]["shrink"] = True
            return {"goal": goal, "source": "sarvam", "steps": steps}
        except Exception:
            return self.mock.plan(goal)

    def reflect(self, step, outcome):
        if not self.key:
            return self.mock.reflect(step, outcome)
        try:
            data = _parse_json_block(
                _content(_post_chat(
                    [{"role": "system", "content": REFLECT_PROMPT},
                     {"role": "user", "content": json.dumps({"step": step, "outcome": outcome})}],
                    self.key)))
            action = data.get("action")
            if action == "continue":
                return {"action": "continue", "note": str(data.get("note", "step verified"))[:200]}
            if action == "replan":
                new_step = dict(step, min=1, shrink=True, attempt=step.get("attempt", 0) + 1)
                if isinstance(data.get("new_step"), dict):
                    new_step.update(data["new_step"])
                return {"action": "replan",
                        "note": str(data.get("note", "shrinking the failed step further"))[:200],
                        "new_step": new_step}
            raise ValueError("bad action")
        except Exception:
            return self.mock.reflect(step, outcome)
