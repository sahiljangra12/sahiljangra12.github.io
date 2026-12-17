"""Regression checks for publishing a model. Run with python test_promotion.py."""
import json
from pathlib import Path
import tempfile
import unittest
import scorecard

cfg = json.loads(Path(__file__).with_name("config.json").read_text())
model = cfg["models"][0]


def exam(count, correct):
    return {"summary": {"model": model["base"], "n": count, "accuracy": correct/count, "right_tool": 1,
                        "new_kinds_of_table": 1, "skills": {"stat": {"n": count, "accuracy": correct/count}}},
            "cases": [dict(id=i, question=f"Question {i}", skill="stat", passed=i < correct) for i in range(count)]}


def entry(base):
    return scorecard.build(cfg, model, exam(30, 28), base, {}, "candidate", "lab", True)


class Promotion(unittest.TestCase):
    def test_baseline(self):
        self.assertFalse(entry(None)["graduated"])
        self.assertFalse(entry(exam(19, 1))["graduated"])
        self.assertFalse(entry(exam(20, 20))["graduated"])
        self.assertEqual(entry(exam(20, 19))["graduated"], ["stat"])
        unrelated = exam(20, 1)
        unrelated["cases"][0]["question"] = "Different question"
        self.assertFalse(entry(unrelated)["graduated"])

    def test_keep_published_skills(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "card.json"
            previous = dict(entry(exam(20, 19)), version="stable")
            scorecard.merge(path, cfg, previous)
            for new in [entry(None), dict(previous, version="unavailable", published=False)]:
                card = scorecard.merge(path, cfg, new)
                self.assertEqual(card["models"][0]["version"], "stable")


if __name__ == "__main__":
    unittest.main()
