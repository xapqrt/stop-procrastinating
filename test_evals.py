"""Gate lock: the eval harness result must stay a full pass in the suite.

Runs evals.main() once (mock provider, fast) and checks the written
evals_results.json: every scenario passes, score == of, score >= gate.
"""
import json
import os
import unittest

import evals

HERE = os.path.dirname(os.path.abspath(__file__))


class GateLock(unittest.TestCase):
    def test_gate_lock(self):
        rc = evals.main()
        res = json.load(open(os.path.join(HERE, "evals_results.json")))
        with open(os.path.join(HERE, "scenarios.json")) as f:
            n = len(json.load(f))
        self.assertEqual(rc, 0)
        self.assertEqual(res["of"], n)
        self.assertEqual(res["score"], res["of"])
        self.assertGreaterEqual(res["score"], res["gate"])
        self.assertTrue(res["gate_pass"])


if __name__ == "__main__":
    unittest.main()
