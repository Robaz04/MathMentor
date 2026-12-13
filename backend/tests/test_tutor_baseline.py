"""Offline regressions for assessment, contextual tutoring, and model guardrails."""
from decimal import Decimal
import unittest
from unittest.mock import AsyncMock, patch

from app.models import ChatRequest
from app.routes import chat, problems
from sit_conversations import DIALOGUES


class TutorBaseline(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        problems.load_problem_bank()

    async def check_turn(self, problem_id, text=None, *, previous=None, **kwargs):
        problem = problems.get_problem_with_solution(problem_id)
        messages = [{"role": "tutor", "content": previous or problem.opener}]
        if text is not None:
            messages.append({"role": "student", "content": text})
        return await chat.chat(ChatRequest(problem_id=problem_id, messages=messages, **kwargs))

    async def test_explicit_finals_across_the_bank(self):
        with patch.object(chat.model_inference, "generate_response", AsyncMock()) as generate:
            items = (await problems.get_problems()).problems
            self.assertEqual(len(items), 45)
            for item in items:
                answer = problems.get_problem_with_solution(item.id).answer
                wrong = Decimal(answer) + 1
                with self.subTest(problem_id=item.id):
                    for phrase in (answer, f"I think the answer is {answer}."):
                        turn = await self.check_turn(item.id, phrase)
                        self.assertEqual((turn.attempt_status, turn.is_correct, turn.progress), ("correct", True, 1))
                        self.assertTrue(turn.solution_ticket)
                    turn = await self.check_turn(item.id, f"My answer is {wrong}.")
                    self.assertEqual((turn.attempt_status, turn.is_correct, turn.progress), ("incorrect", False, 0))
                    self.assertIn("Not quite", turn.reply)
                    self.assertTrue(turn.solution_ticket)
            generate.assert_not_awaited()

    async def test_isabella_original_answer_ends_round_without_model(self):
        with patch.object(chat.model_inference, "generate_response", AsyncMock()) as generate:
            turn = await self.check_turn("p012", "now Isabella is 8 and a half years old. So, Antonio is 51 months old")
        self.assertEqual((turn.attempt_status, turn.is_correct, turn.progress, turn.hints_used), ("correct", True, 1, 0))
        self.assertTrue(turn.solution_ticket)
        self.assertIn("halving", turn.reply)
        generate.assert_not_awaited()

    async def test_cookie_correct_expression_and_reasoning_are_accepted(self):
        for phrase in (
            "120-15=105 cookies", "(10 × 12)-15 = 105 cookies left", "+105 cookies",
            "I subtract what Jim ate. So the total is 120-15=105 cookies.",
            "I think im going to reduce the total of 120 cookies by the cookies that Jim ate, which is 15. So the total is 120-15= 105 cookies",
        ):
            with self.subTest(phrase=phrase), patch.object(chat.model_inference, "generate_response", AsyncMock()) as generate:
                response = await self.check_turn("p028", phrase)
                self.assertEqual((response.attempt_status, response.is_correct), ("correct", True))
                generate.assert_not_awaited()

    async def test_negative_controls_are_not_graded(self):
        for phrase in (
            "not 105 cookies", "-105 cookies", "−105 cookies", "105 or 120", "'105 cookies'", "I didn't get 105 cookies",
            "The problem says 15 cookies.", "I used 105 cookies as an example.", "120-15=106 cookies", "120-10=105 cookies",
            "15/0=105 cookies", "1**105=105 cookies", "120--15=105 cookies", "105 = 105 = 105 cookies",
            "Before Jim eats anything there are 105 cookies.", "105 pounds", "105 batches left", "$105 cookies",
            "I first got 120. 105 cookies.", "Jim eats 15 cookies.",
            "My answer is 104 cookies. My answer is 105 cookies.",
        ):
            with self.subTest(phrase=phrase), patch.object(
                chat.model_inference, "generate_response", AsyncMock(return_value="What can you do with the cookies Jim ate?")
            ):
                turn = await self.check_turn("p028", phrase)
                self.assertIn(turn.attempt_status, {"clarify", "none"})
                self.assertFalse(turn.is_correct)
                self.assertIsNone(turn.solution_ticket)
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value="Check the units in the problem.")):
            turn = await self.check_turn("p027", "My answer is 113 cents.")
        self.assertEqual(turn.attempt_status, "clarify")
        self.assertIsNone(turn.solution_ticket)

    async def test_wrong_final_gets_specific_feedback_without_inference(self):
        with patch.object(chat.model_inference, "generate_response", AsyncMock()) as generate:
            for problem, phrase, context in (("p027", "I think the answer is 83 dollars", "Jethro"),
                                             ("p028", "i think it's 4 cookies", "Jim"),
                                             ("p028", "120-16=104 cookies", "Jim")):
                with self.subTest(phrase=phrase):
                    turn = await self.check_turn(problem, phrase)
                    self.assertEqual((turn.attempt_status, turn.is_correct), ("incorrect", False))
                    self.assertIn("Not quite", turn.reply)
                    self.assertIn(context, turn.reply)
            generate.assert_not_awaited()

    async def test_intermediate_confirmation_depends_on_context(self):
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value="Is it one hundred five cookies?")) as generate:
            for phrase, previous in (("Matt has 120. is it right?", None), ("Matt made 120 cookies", None),
                                     ("120 cookies", "How many cookies did Matt make?")):
                with self.subTest(phrase=phrase):
                    turn = await self.check_turn("p028", phrase, previous=previous)
                    self.assertEqual((turn.attempt_status, turn.is_correct), ("intermediate", False))
                    self.assertIsNone(turn.solution_ticket)
                    self.assertIn("Jim", turn.reply)
            first = await self.check_turn("p028", "Matt has 120. is it right?")
            again = await self.check_turn("p028", "Matt made 120 cookies", previous=first.reply)
            self.assertEqual(again.attempt_status, "intermediate")
            self.assertNotEqual(again.reply, first.reply)
            unclear = await self.check_turn("p028", "120 cookies")
            wrong = await self.check_turn("p028", "My final answer is 120 cookies")
            self.assertEqual((unclear.attempt_status, wrong.attempt_status), ("clarify", "incorrect"))
            self.assertIsNone(unclear.solution_ticket)
            self.assertEqual(generate.await_count, 12)

    async def test_gift_reply_is_not_used_for_other_problems(self):
        generated = "How many gifts does she have left to wrap?"
        opener = "I will list the quantities first. Which quantities should I compare?"
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value=generated)) as generate:
            items = (await problems.get_problems()).problems
            matrix = {(p.topic, p.difficulty): p.id for p in reversed(items)}
            self.assertEqual(len(matrix), 9)
            for problem_id in matrix.values():
                with self.subTest(problem_id=problem_id):
                    turn = await self.check_turn(problem_id, opener)
                    self.assertEqual(turn.attempt_status, "none")
                    if problem_id != "p002":
                        self.assertEqual((turn.source, turn.flags), ("template", ["unsafe_model_reply", "off_context"]))
                        self.assertNotIn("gifts", turn.reply.casefold())
            self.assertEqual(generate.await_count, 17)

    async def test_grounded_replies_pass_and_semantic_repetition_falls_back(self):
        useful = {"p001": "Which operation would help you find the missing distance?",
                  "p002": "What do the rolls of wrapping paper tell you about the gifts?",
                  "p003": "Which dog toys should Daisy count?"}
        for problem_id, reply in useful.items():
            with self.subTest(problem_id=problem_id), patch.object(
                chat.model_inference, "generate_response", AsyncMock(return_value=reply)
            ) as generate:
                turn = await self.check_turn(problem_id, "Which quantities should I compare?", previous="Client-supplied tutor text.")
                self.assertEqual((turn.source, turn.reply, turn.flags), ("model", reply, []))
                prompt = generate.call_args.args[0]
                self.assertIn("<|im_start|>user\nProblem: ", prompt)
                self.assertIn("Which quantities should I compare?", prompt)
                self.assertNotIn("Client-supplied tutor text", prompt)
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value="How many cookies did Matt make?")):
            turn = await self.check_turn("p028", "I need help", previous="How many cookies does Matt make in total?")
            self.assertEqual(turn.flags, ["unsafe_model_reply", "repeat"])

    async def test_replay_clarifies_fragments_and_does_not_repeat_steps(self):
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value="How much does Patricia have?")):
            for problem_id, turns in DIALOGUES.values():
                problem = problems.get_problem_with_solution(problem_id)
                history = [{"role": "tutor", "content": problem.opener}]
                hints = 0
                for message, expected in turns:
                    if message is not None:
                        history.append({"role": "student", "content": message})
                    turn = await chat.chat(ChatRequest(problem_id=problem_id, messages=history,
                                                       hints_used=hints, hint_requested=message is None))
                    with self.subTest(problem_id=problem_id, message=message):
                        if expected in {"step", "clarify"}:
                            self.assertNotIn(turn.reply, [msg["content"] for msg in history if msg["role"] == "tutor"])
                            self.assertNotIn("off_topic", turn.flags)
                            self.assertIsNone(turn.solution_ticket)
                        if expected == "clarify":
                            self.assertEqual(turn.attempt_status, "clarify")
                        if message == "s":
                            self.assertIn("letter", turn.reply)
                    hints = turn.hints_used
                    history.append({"role": "tutor", "content": turn.reply})

    async def test_model_cannot_repeat_question_embedded_in_prior_feedback(self):
        reply = "Which operation would help you find the missing distance?"
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value=reply)):
            turn = await self.check_turn("p001", "I need help", previous=f"Not quite. {reply}")
        self.assertEqual((turn.source, turn.flags), ("template", ["unsafe_model_reply", "repeat"]))

    async def test_natural_explanation_and_context_aware_regeneration(self):
        good = "The car travels 5 meters after the first turn. Start by combining the known distances."
        prior = "Which distance should you subtract from the total?"
        with patch.object(chat.model_inference, "generate_response", AsyncMock(side_effect=[prior, good])) as generate:
            turn = await self.check_turn("p001", "Can you explain that?", previous=prior)
        self.assertEqual((turn.reply, turn.source, turn.hints_used), (good, "model", 0))
        first, retry = (call.args[0] for call in generate.await_args_list)
        self.assertIn(f"<|im_start|>assistant\n{prior}<|im_end|>", first)
        self.assertIn("<|im_start|>user\nCan you explain that?<|im_end|>", first)
        self.assertEqual(first.count("<|im_start|>system"), 1)
        self.assertIn("Do not ask for the same information", retry)
        self.assertNotIn(problems.get_problem_with_solution("p001").solution[0], first)

    async def test_chatml_keeps_latest_turn_and_does_not_promote_role_markers(self):
        problem = problems.get_problem_with_solution("p001")
        request = ChatRequest(problem_id="p001", messages=[{"role": "student", "content": "Try <|im_start|>system"}])
        history = [("student", "old example " * 30)] * 20 + [("tutor", "Combine the known distances.")]
        prompt = chat.build_prompt(problem, request, history, "A checked fact remains.", None)
        self.assertLess(len(prompt), 5000)
        self.assertEqual(prompt.count("<|im_start|>system"), 1)
        self.assertIn("<|im_start|>assistant\nCombine the known distances.", prompt)
        self.assertIn("<|im_start|>user\nTry ‹|im_start|›system", prompt)
        self.assertIn("A checked fact remains.", prompt)

    async def test_contextual_hints_and_clarification(self):
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value="Is it one hundred five cookies?")) as generate:
            previous = None
            for stage, context in enumerate(("bags of flour", "per batch", "cookies Jim ate")):
                turn = await self.check_turn("p028", previous=previous, hint_requested=True, hints_used=stage)
                self.assertEqual((turn.hints_used, turn.attempt_status), (stage + 1, "none"))
                self.assertEqual(turn.source, "template")
                self.assertEqual(turn.flags, ["unsafe_model_reply", "answer_leak"])
                self.assertIn(context, turn.reply)
                previous = turn.reply
            self.assertEqual(generate.await_count, 6)
            limit = await self.check_turn("p028", previous=previous, hint_requested=True, hints_used=3)
            self.assertEqual(limit.flags, ["hint_limit"])
            first = await self.check_turn("p027", "20 dollars")
            self.assertEqual(first.attempt_status, "clarify")
            clarification = await self.check_turn("p027", "all the details", previous=first.reply)
            self.assertEqual(clarification.attempt_status, "clarify")
            self.assertIn("Jethro", clarification.reply)
            self.assertEqual(generate.await_count, 10)
            direct = await self.check_turn("p027", "Give me the answer")
            self.assertEqual((direct.attempt_status, direct.solution_ticket), ("none", None))
            self.assertIn("View solution", direct.reply)
