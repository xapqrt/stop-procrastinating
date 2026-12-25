"""Mock tool surface: notes, timer, streak, plan. File-backed JSON, stdlib only.

Every tool takes state_dir first plus arbitrary kwargs and returns a
JSON-able result. Mock results come from file state so evals are deterministic.
"""

import datetime
import json
import os
import time


def _path(state_dir, name):
    return os.path.join(state_dir, name)


def _read(state_dir, name, default):
    p = _path(state_dir, name)
    if not os.path.exists(p):
        return default
    with open(p) as f:
        return json.load(f)


def _write(state_dir, name, data):
    with open(_path(state_dir, name), "w") as f:
        json.dump(data, f, indent=2)


def notes_add(state_dir, text, **_):
    notes = _read(state_dir, "notes.json", [])
    notes.append({"text": text, "ts": time.time()})
    _write(state_dir, "notes.json", notes)
    return {"count": len(notes)}


def notes_list(state_dir, **_):
    return _read(state_dir, "notes.json", [])


def timer_start(state_dir, **_):
    s = _read(state_dir, "timer.json", {"running": False, "sessions": 0})
    if not (s.get("running") and s.get("started")):
        s["running"] = True
        s["started"] = time.time()
    _write(state_dir, "timer.json", s)
    return {"running": True}


def timer_stop(state_dir, **_):
    s = _read(state_dir, "timer.json", {"running": False, "sessions": 0})
    if s.get("running"):
        s["focus_seconds"] = s.get("focus_seconds", 0) + max(0, time.time() - s.get("started", time.time()))
        s["sessions"] = s.get("sessions", 0) + 1
    s["running"] = False
    _write(state_dir, "timer.json", s)
    return {"running": False, "sessions": s["sessions"]}


def streak_increment(state_dir, **_):
    st = _read(state_dir, "streak.json", {"count": 0, "day": None})
    today = datetime.date.today().isoformat()
    yesterday = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    if st.get("day") != today:
        st["count"] = st["count"] + 1 if st.get("day") == yesterday else 1
        st["day"] = today
        _write(state_dir, "streak.json", st)
    return {"count": st["count"]}


def streak_get(state_dir, **_):
    return _read(state_dir, "streak.json", {"count": 0, "day": None})


def plan_add(state_dir, text, **_):
    plan = _read(state_dir, "plan.json", [])
    plan.append({"text": text, "done": False, "ts": time.time()})
    _write(state_dir, "plan.json", plan)
    return {"count": len(plan)}


def plan_list(state_dir, **_):
    return _read(state_dir, "plan.json", [])


TOOLS = {
    "notes_add": notes_add,
    "notes_list": notes_list,
    "timer_start": timer_start,
    "timer_stop": timer_stop,
    "streak_increment": streak_increment,
    "streak_get": streak_get,
    "plan_add": plan_add,
    "plan_list": plan_list,
}
