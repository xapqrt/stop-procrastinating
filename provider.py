"""Provider interface + deterministic MockProvider.

plan(goal) returns a step list. reflect(step, outcome) returns a verdict dict
with action continue or replan. The mock is a canned JSON playbook keyed by
goal keywords, so every run is reproducible and the eval harness can grade it.
"""

import json
import os


class Provider:
    def plan(self, goal):
        raise NotImplementedError

    def reflect(self, step, outcome):
        raise NotImplementedError


class MockProvider(Provider):
    """Deterministic playbook provider. Real Sarvam provider lands later behind the same interface."""

    def __init__(self, playbook_path=None):
        base = os.path.dirname(os.path.abspath(__file__))
        self.path = playbook_path or os.path.join(base, "playbook.json")
        with open(self.path) as f:
            self.playbook = json.load(f)

    def match(self, goal):
        text = goal.lower()
        for entry in self.playbook:
            for kw in entry.get("keywords", []):
                if kw in text:
                    return entry
        return self.playbook[-1]

    def plan(self, goal):
        entry = self.match(goal)
        steps = [dict(s) for s in entry["steps"]]
        steps[0]["min"] = 2
        steps[0]["shrink"] = True
        return {"goal": goal, "source": entry.get("name", "generic"), "steps": steps}

    def reflect(self, step, outcome):
        if outcome.get("ok"):
            return {"action": "continue", "note": "step verified"}
        attempt = step.get("attempt", 0)
        return {
            "action": "replan",
            "note": "shrinking the failed step further",
            "new_step": dict(step, min=1, shrink=True, attempt=attempt + 1),
        }
