"""Entirely synthetic plumbing. No live solver, reviewer or project."""
from copy import deepcopy
from unittest import TestCase

from tools import skill_experiment as lab


class Pilot(TestCase):
    def setUp(self):
        self.plan = dict(model="synthetic", reviewModel="other", reviewer="judge",
                         seed="secret synthetic seed", revision="1"*40, seconds=60, tokens=300,
                         retries=1, variants={a: lab.sha256(("material " + a).encode()).hexdigest() for a in lab.ARMS},
                         cases=[dict(family=str(i), question=f"synthetic question {i}",
                                     gap="synthetic key", alternatives=[]) for i in range(12)])
        frozen = lab.freeze(self.plan)
        self.pin = frozen["frozen"]
        self.tasks = frozen["tasks"]
        self.answers = [dict(ticket=t["ticket"], status="answered", answer="synthetic text",
                             solver="worker", tokens=12, seconds=3, retries=1) for t in self.tasks]

    def test_one_ticket_hides_allocation_and_key(self):
        ticket = self.tasks[0]
        request = lab.solver(self.plan, self.pin, ticket["ticket"], "material " + ticket["arm"])
        self.assertEqual(set(request), {"question", "material", "budget"})
        self.assertEqual(request["question"], ticket["question"])
        with self.assertRaises(ValueError):
            lab.solver(self.plan, self.pin, ticket["ticket"], "changed")

    def test_blinded_batch_and_costs(self):
        self.assertEqual(self.tasks, lab.freeze(self.plan)["tasks"])
        self.assertEqual(len({t["ticket"] for t in self.tasks}), 60)
        self.answers.pop()
        for row, status in zip(self.answers, ("unapproved", "timeout", "stopped")):
            row.update(status=status, answer=None, tokens=None)
        batch = lab.review(self.plan, self.pin, self.answers)
        self.assertEqual(len(batch), 56)
        self.assertTrue(all(set(r) == {"code", "answer", "question"} for r in batch))
        self.assertNotEqual(batch[0]["code"], lab.digest([self.pin, self.answers[3]]))
        reasons = {k: {"pass": True, "reason": "checked"} for k in lab.CRITERIA}
        marks = [dict(code=b["code"], reviewer="judge", progress=True, reason="valid",
                      overclaim=i == 0, **reasons) for i, b in enumerate(batch[:-1])]
        result = lab.score(self.plan, self.pin, self.answers, marks)
        self.assertFalse(result["applied"])
        arms = list(result["arms"].values())
        self.assertEqual(sum(r["planned"] for r in arms), 60)
        self.assertEqual(sum(r["validProgress"] for r in arms), 54)
        self.assertEqual(sum(r["unjudged"] for r in arms), 1)
        self.assertEqual(sum(r["cost"]["retries"]["subtotal"] for r in arms), 59)
        self.assertTrue(any(r["cost"]["tokens"]["total"] is None for r in arms))
        marks[0]["scope"] = {"pass": True, "reason": ""}
        with self.assertRaises(ValueError):
            lab.score(self.plan, self.pin, self.answers, marks)

    def test_change_leakage_or_excess(self):
        changed = deepcopy(self.plan)
        changed["model"] = "another"
        with self.assertRaises(ValueError):
            lab.review(changed, self.pin, [])
        for change in (dict(solver="judge"), dict(retries=2), dict(tokens=301),
                       dict(seconds=61), dict(arm="A"), dict(ticket="unknown")):
            with self.assertRaises(ValueError):
                lab.review(self.plan, self.pin, [dict(self.answers[0], **change)])
        with self.assertRaises(ValueError):
            lab.review(self.plan, self.pin, [self.answers[0]] * 2)
        with self.assertRaises(ValueError):
            lab.freeze(dict(self.plan, cases=self.plan["cases"][:-1]))
