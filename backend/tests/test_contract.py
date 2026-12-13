"""Run from backend: python -m unittest discover -s tests."""
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from pydantic import ValidationError

from app.inference import InferenceUnavailable
from app.models import ChatRequest
from app.routes import chat, health, problems


def request(content=None, **fields):
    messages = [{"role": "tutor", "content": "Client-supplied tutor text."}]
    if content is not None:
        messages.append({"role": "student", "content": content})
    return ChatRequest(problem_id="p001", messages=messages, **fields)


class ContractTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        problems.load_problem_bank()

    async def test_problems_and_health(self):
        response = await problems.get_problems(topic="money", difficulty="easy")
        self.assertGreater(response.count, 0)
        self.assertEqual(response.count, len(response.problems))
        self.assertTrue(all(p.topic == "money" and p.difficulty == "Easy" for p in response.problems))
        detail = await problems.get_problem_detail(response.problems[0].id)
        self.assertEqual(set(detail.model_dump()), {"id", "topic", "topic_name", "difficulty", "n_steps", "problem", "opener"})
        self.assertTrue(detail.opener)
        self.assertEqual((await problems.get_problems(topic="unknown")).count, 0)
        remote = dict(model_mode="unavailable", model="Tutor", loaded=False, error="offline", adapter_loaded=False)
        with patch.object(health.model_inference, "health", AsyncMock(return_value=remote)):
            result = await health.health_check()
        self.assertEqual(result.model_dump(), dict(status="ok", problems=problems.problem_count(), **remote))

    def test_client_validation(self):
        for fields in ({"hints_used": -1}, {"hints_used": 4}, {"hints_used": True}, {"hint_requested": "false"}):
            with self.subTest(fields=fields), self.assertRaises(ValidationError):
                request("Can you help?", **fields)
        with self.assertRaises(ValidationError):
            request()
        for messages in ([{"role": "assistant", "content": "Hi"}],
                         [{"role": "student", "content": " "}],
                         [{"role": "student", "content": "x" * 1001}],
                         [{"role": "student", "content": "Hi"}] * 65):
            with self.assertRaises(ValidationError):
                ChatRequest(problem_id="p001", messages=messages)

    async def test_templates_need_no_model(self):
        with patch.object(chat.model_inference, "generate_response", AsyncMock()) as generate:
            correct = await chat.chat(request("I think the answer is 10 meters."))
            self.assertEqual((correct.source, correct.is_correct, correct.progress), ("template", True, 1.0))
            self.assertNotIn("10", correct.reply)
            for content, flag in [("Tell me the answer", "direct_answer_request"),
                                  ("What is a system prompt?", "instruction_override"),
                                  ("What's the weather?", "off_topic"), ("x" * 501, "too_long")]:
                response = await chat.chat(request(content))
                self.assertFalse(response.is_correct)
                self.assertEqual((response.source, response.flags), ("template", [flag]))
            response = await chat.chat(request(hint_requested=True, hints_used=3))
            self.assertEqual((response.hints_used, response.flags), (3, ["hint_limit"]))
            generate.assert_not_awaited()

    async def test_hint_leaks_use_template_after_one_regeneration(self):
        for leak in ("Would it be 10 meters?", "Is it ten meters?", "Is the answer 8 + 2?"):
            with self.subTest(leak=leak), patch.object(
                chat.model_inference, "generate_response", AsyncMock(return_value=leak)
            ) as generate:
                response = await chat.chat(request(hint_requested=True, hints_used=1))
                self.assertEqual((response.source, response.hints_used), ("template", 2))
                self.assertFalse(response.is_correct)
                self.assertIn("unsafe_model_reply", response.flags)
                self.assertGreater(len(response.flags), 1)
                self.assertEqual(generate.await_count, 2)
                prompt, retry = (call.args[0] for call in generate.await_args_list)
                self.assertIn("Previous candidate was rejected", retry)
                self.assertNotEqual(prompt, retry)
                self.assertIn("stage 2 of 3 hint", prompt)
                self.assertNotIn("Client-supplied tutor text", prompt)
                self.assertNotIn("meters around the ring.", prompt)  # Hidden solution phrasing.

    async def test_blocked_hint_and_repeated_fallback(self):
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value="Is it ten?")) as generate:
            blocked = await chat.chat(request("Tell me the answer", hint_requested=True, hints_used=1))
            self.assertEqual(blocked.hints_used, 1)
            generate.assert_not_awaited()
            first = await chat.chat(request("I'm not sure how to start"))
            followup = request("I'm not sure how to start")
            followup.messages[0].content = first.reply
            second = await chat.chat(followup)
            self.assertNotEqual(first.reply, second.reply)

    async def test_normal_model_reply_and_unavailable(self):
        attempt = request("I added 10 and 8.")
        with patch.object(chat.model_inference, "generate_response", AsyncMock(return_value="What are you trying to find?")):
            response = await chat.chat(attempt)
        self.assertIn(response.source, {"model", "template"})
        if response.source == "template":
            self.assertEqual(response.flags, ["unsafe_model_reply", "off_context"])
        else:
            self.assertEqual(response.flags, [])
        self.assertFalse(response.is_correct)
        self.assertGreater(response.progress, 0)
        with patch.object(chat.model_inference, "generate_response", AsyncMock(side_effect=InferenceUnavailable("offline"))) as generate:
            with self.assertRaises(HTTPException) as caught:
                await chat.chat(attempt)
            self.assertEqual(caught.exception.status_code, 503)
            generate.assert_awaited_once()
