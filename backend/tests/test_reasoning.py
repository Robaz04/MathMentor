"""Offline checks: python -m unittest discover -s tests -p test_reasoning.py"""
import json
from pathlib import Path
import unittest

from app.assessment import assess, reasoning_notes
from app.models import MAX_STUDENT_CHARS, ProblemDetail


class ReasoningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bank = Path(__file__).resolve().parents[2] / "data" / "problem_bank" / "problem_bank.json"
        cls.problems = {row["id"]: ProblemDetail(**row) for row in json.loads(bank.read_text(encoding="utf-8"))}

    def check_notes(self, problem_id, text, *expected):
        problem = self.problems[problem_id]
        notes = reasoning_notes(text, problem)
        for phrase in expected:
            self.assertIn(phrase, notes)
        self.assertNotIn(problem.answer, notes)
        self.assertNotRegex(notes, r"\d")
        return notes

    def test_carmen_mixed_reasoning(self):
        notes = self.check_notes("p027", (
            "Is it right? Because Jethro has 20 dollars which is one of a third of Patricia (60 dollars). "
            "And Carmen needs has 3 dollars which is 7 dollars short (3+7=10) of twice Jethro has (20 dollars)."
        ), "Jethro's amount checks out", "Carmen's needs another look", "Double Jethro's amount", "subtract")
        self.assertNotIn("equation does not balance", notes)
        self.check_notes("p027", "Jethro has 20 dollars and Carmen has 3 dollars.", "Jethro's amount checks out", "Carmen's needs another look")
        self.check_notes("p027", "60/3=20. 20×2=40.", "correctly doubled Jethro's amount")

    def test_isabella_and_antonio_replay(self):
        problem = self.problems["p012"]
        for text in ("now Isabella is 8 and a half years old. So, Antonio is 51 months old", "51 months old?",
                     "4 years and 3 months", "102 / 2 = 51 months"):
            with self.subTest(text=text):
                self.assertEqual(assess(text, problem, "How many months old is Antonio?"), "correct")
        self.assertEqual(assess("8 and a half years old", problem, "How old is Isabella now?"), "intermediate")
        self.assertEqual(assess("Antonio is 51 years old", problem, ""), "incorrect")
        self.assertEqual(assess("Antonio is 50 months. Antonio is 51 months.", problem, ""), "clarify")
        self.assertEqual(assess("51 or 52 months?", problem, ""), "clarify")
        self.assertEqual(assess("Isabella is 51 months old", problem, ""), "none")

    def test_spelled_out_arithmetic(self):
        self.check_notes("p001", "Five plus eight is thirteen meters so far.", "add up correctly")
        self.check_notes("p027", "Patricia has sixty dollars, so I divided by three and got twenty. I added seven to twice his amount.",
                         "division for Jethro checks out", "not adding")

    def test_cookie_progress(self):
        examples = (
            ("4 × 5 = 20 pounds of flour", "flour checks out"),
            ("Matt made 10 batches.", "batch count checks out"),
            ("Matt has 120. Is it right?", "Subtract what Jim ate"),
            ("Matt made 120 cookies", "Subtract what Jim ate"),
            ("20/2=10 batches. 10×12=120 cookies.", "Subtract what Jim ate"),
            ("Jim eats 15 cookies.", "comes out of Matt's starting count"),
        )
        for text, expected in examples:
            with self.subTest(text=text):
                self.check_notes("p028", text, expected)
        problem = self.problems["p028"]
        self.assertEqual(reasoning_notes("120 cookies", problem), "")
        self.assertEqual(assess("120 cookies", problem, "How many cookies did Matt make?"), "intermediate")

    def test_arithmetic_self_contradictions(self):
        for problem in ("p027", "p028", "p029"):
            for text in ("120-15=106 cookies", "I computed (3+7=11).", "I got 10 × 12 = 121 cookies."):
                with self.subTest(problem=problem, text=text):
                    self.check_notes(problem, text, "equation does not balance", "Recalculate")
        self.assertEqual(assess("120-15=106 cookies", self.problems["p028"], ""), "clarify")
        self.assertEqual(assess("120-15=105 cookies", self.problems["p028"], ""), "correct")

    def test_unknown_or_ambiguous(self):
        for text in (
            "Matt made 120 cookies or 130 cookies.", "'Matt made 120 cookies'", "If Jim eats 15 cookies.",
            "Jim eats 14 cookies.", "15/0=105 cookies", "1**105=105 cookies", "105 = 106 = 105 cookies",
            "3 ^ 2 = 9", "3 ^2=9", "3=2 ^ 2", "120-15=105 cookies", "I need help", "x" * (MAX_STUDENT_CHARS + 1),
        ):
            with self.subTest(text=text):
                self.assertEqual(reasoning_notes(text, self.problems["p028"]), "")
        self.assertEqual(reasoning_notes("Matt made 120 cookies", self.problems["p029"]), "")
        updated = self.problems["p028"].model_copy(update={"step_results": []})
        self.assertEqual(reasoning_notes("Matt made 120 cookies", updated), "")
