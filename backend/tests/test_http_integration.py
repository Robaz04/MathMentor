"""Offline loopback baseline. From backend: python -m unittest discover -s tests -p test_http_integration.py -v"""
import json
import socket
import unittest
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from os import environ
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch

import uvicorn
from pydantic import SecretStr

from app.config import settings
from app.main import app
from app.routes import problems

TOKEN = "offline-test-token"
SAFE_REPLY = "Which operation would help you find the missing distance?"
UNAVAILABLE = {"detail": "The tutor is not ready yet. Try again."}
UNREACHABLE = "Could not reach inference. Check the Colab tunnel and URL."


class InferenceStub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle_request(self):
        auth = self.headers.get("Authorization")
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(raw) if raw else None
        self.server.calls.append((self.command, self.path, auth, body))
        if auth != f"Bearer {TOKEN}":
            status, payload = 401, {}
        elif (self.command, self.path) == ("GET", "/health"):
            status, payload = self.server.health
        elif (self.command, self.path) == ("POST", "/generate"):
            response = self.server.generation
            if response is None:
                return  # Close connection without HTTP response headers.
            if isinstance(response, Event):
                response.wait(5)  # Withhold headers until timeout test releases us.
                return
            status, payload = response
        else:
            status, payload = 404, {}
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = handle_request


class HTTPIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.upstream = ThreadingHTTPServer(("127.0.0.1", 0), InferenceStub)
        cls.addClassCleanup(cls.upstream.server_close)
        worker = Thread(target=cls.upstream.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        cls.addClassCleanup(worker.join, 5)
        cls.addClassCleanup(cls.upstream.shutdown)
        env = patch.dict(environ, {"no_proxy": "127.0.0.1"})
        env.start()
        cls.addClassCleanup(env.stop)
        config = patch.multiple(
            settings, INFERENCE_URL=f"http://127.0.0.1:{cls.upstream.server_port}",
            INFERENCE_TOKEN=SecretStr(TOKEN), INFERENCE_TIMEOUT_SECONDS=2,
        )
        config.start()
        cls.addClassCleanup(config.stop)
        bank = Path(__file__).resolve().parents[2] / "data" / "problem_bank" / "problem_bank.json"
        bank_patch = patch.multiple(problems, PROBLEM_BANK_PATH=bank, _problem_bank=None)
        bank_patch.start()
        cls.addClassCleanup(bank_patch.stop)

        listener = socket.create_server(("127.0.0.1", 0))
        cls.addClassCleanup(listener.close)
        cls.api_port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", ws="none", lifespan="on"))
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        cls.addClassCleanup(cls.stop_api, server, worker)
        if cls.request("GET", "/")[0] != 200:
            raise RuntimeError("FastAPI startup did not return HTTP 200")

    @staticmethod
    def stop_api(server, worker):
        server.should_exit = True
        worker.join(5)
        if worker.is_alive():
            raise RuntimeError("FastAPI server did not shut down")

    @classmethod
    def request(cls, method, path, body=None):
        if body is not None and not isinstance(body, bytes):
            body = json.dumps(body).encode()
        conn = HTTPConnection("127.0.0.1", cls.api_port, timeout=5)
        try:
            conn.request(method, path, body=body, headers={"Content-Type": "application/json"})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def setUp(self):
        self.upstream.calls = []
        self.upstream.health = 200, dict(
            loaded=True, adapter_loaded=True, model_mode="fine-tuned", model=settings.BASE_MODEL_NAME,
        )
        self.upstream.generation = 200, {"text": SAFE_REPLY}

    def chat(self, content="I added 10 and 8.", *, previous=None, **overrides):
        messages = [] if previous is None else [{"role": "tutor", "content": previous}]
        if content is not None:
            messages.append({"role": "student", "content": content})
        return self.request("POST", "/chat", {"problem_id": "p001", "messages": messages, **overrides})

    def assert_turn(self, result, *, source, hints=0, flags=(), correct=False):
        status, body = result
        self.assertEqual(status, 200, body)
        self.assertEqual((body["source"], body["hints_used"], body["is_correct"]), (source, hints, correct))
        if list(flags) == ["unsafe_model_reply"]:
            self.assertIn("unsafe_model_reply", body["flags"])
            self.assertGreater(len(body["flags"]), 1)
        else:
            self.assertEqual(body["flags"], list(flags))
        self.assertTrue(body["reply"].strip())
        return body

    def prompts(self, count):
        self.assertEqual(len(self.upstream.calls), count)
        for method, path, auth, body in self.upstream.calls:
            self.assertEqual((method, path, auth), ("POST", "/generate", f"Bearer {TOKEN}"))
            self.assertEqual(set(body), {"prompt"})
        return [body["prompt"] for _, _, _, body in self.upstream.calls]

    def assert_unhealthy(self, error):
        status, body = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual((body["status"], body["model_mode"], body["loaded"], body["adapter_loaded"], body["error"]),
                         ("ok", "unavailable", False, False, error))

    def test_health_and_public_problems(self):
        status, body = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual((body["status"], body["model_mode"], body["loaded"], body["adapter_loaded"], body["error"]),
                         ("ok", "fine-tuned", True, True, None))
        self.assertEqual(body["model"], settings.BASE_MODEL_NAME)
        self.assertGreater(body["problems"], 0)
        self.assertEqual(self.upstream.calls, [("GET", "/health", f"Bearer {TOKEN}", None)])
        status, body = self.request("GET", "/problems?topic=money&difficulty=easy")
        self.assertEqual(status, 200)
        self.assertGreater(body["count"], 0)
        self.assertEqual(body["count"], len(body["problems"]))
        for item in body["problems"]:
            self.assertEqual((item["topic"], item["difficulty"]), ("money", "Easy"))
            self.assertEqual(set(item), {"id", "topic", "topic_name", "difficulty", "n_steps", "problem", "opener"})
        item = body["problems"][0]
        self.assertEqual(self.request("GET", f"/problems/{item['id']}"), (200, item))
        self.assertEqual(self.request("GET", "/problems?topic=no-such-topic"), (200, {"count": 0, "problems": []}))
        self.assertEqual(len(self.upstream.calls), 1)

    def test_solution_needs_a_graded_attempt_for_this_problem(self):
        path = "/problems/p001/solution"
        self.assertEqual(self.request("POST", path, {})[0], 422)
        self.assertEqual(self.request("POST", path, {"ticket": "forged"})[0], 403)
        _, unrelated = self.chat("What's the weather?")
        self.assertIsNone(unrelated["solution_ticket"])
        for text, expected in (("My answer is 99 meters.", "incorrect"), ("My answer is 10 meters.", "correct")):
            with self.subTest(expected=expected):
                status, turn = self.chat(text)
                self.assertEqual((status, turn["attempt_status"]), (200, expected))
                self.assertNotIn("solution", turn)
                ticket = turn["solution_ticket"]
                self.assertEqual(self.request("POST", "/problems/p002/solution", {"ticket": ticket})[0], 403)
                tampered = ticket[:-1] + ("0" if ticket[-1] != "0" else "1")
                self.assertEqual(self.request("POST", path, {"ticket": tampered})[0], 403)
                with patch("app.solution_ticket.time", return_value=10**12):
                    self.assertEqual(self.request("POST", path, {"ticket": ticket})[0], 403)
                status, solution = self.request("POST", path, {"ticket": ticket})
                self.assertEqual((status, solution["answer"]), (200, "10"))
                self.assertTrue(solution["steps"])
        self.prompts(0)

    def test_invalid_requests_and_missing_problems_skip_remote(self):
        for overrides in (
            {"problem_id": "bad id"}, {"messages": []}, {"messages": [{"role": "assistant", "content": "Hi"}]},
            {"hints_used": -1}, {"hints_used": 4}, {"hints_used": True}, {"hint_requested": "false"},
        ):
            with self.subTest(overrides=overrides):
                self.assertEqual(self.chat(**overrides)[0], 422)
        self.assertEqual(self.chat(" ")[0], 422)
        self.assertEqual(self.chat("x" * 1001)[0], 422)
        self.assertEqual(self.chat(None, previous=SAFE_REPLY)[0], 422)
        self.assertEqual(self.request("POST", "/chat", b"{")[0], 422)
        missing = (404, {"detail": "Problem not found"})
        self.assertEqual(self.request("GET", "/problems/not-a-problem"), missing)
        self.assertEqual(self.chat(problem_id="not-a-problem"), missing)
        self.prompts(0)

    def test_disconnect_is_unavailable_without_retry(self):
        self.upstream.generation = None
        self.assertEqual(self.chat(), (503, UNAVAILABLE))
        self.prompts(1)

    def test_timeout_is_unavailable_without_retry(self):
        release = Event()
        self.upstream.generation = release
        try:
            with patch.object(settings, "INFERENCE_TIMEOUT_SECONDS", 0.5):
                self.assertEqual(self.chat(), (503, UNAVAILABLE))
            self.prompts(1)
        finally:
            release.set()

    def test_malformed_or_invalid_remote_payloads(self):
        for payload in (b"{broken", [], {}, {"text": 3}, {"text": " "}):
            with self.subTest(payload=payload):
                self.upstream.calls.clear()
                self.upstream.generation = 200, payload
                self.assertEqual(self.chat(), (503, UNAVAILABLE))
                self.prompts(1)
        self.upstream.health = 200, b"{broken"
        self.assert_unhealthy(UNREACHABLE)

    def test_wrong_token_is_rejected_by_remote(self):
        with patch.object(settings, "INFERENCE_TOKEN", SecretStr("wrong-token")):
            self.assertEqual(self.chat(), (503, UNAVAILABLE))
            self.assert_unhealthy("Inference authentication failed. Check INFERENCE_TOKEN.")
        self.assertEqual([call[:3] for call in self.upstream.calls], [
            ("POST", "/generate", "Bearer wrong-token"), ("GET", "/health", "Bearer wrong-token"),
        ])

    def test_busy_response_and_explicit_hint_retry(self):
        for code in (429, 503):
            with self.subTest(code=code):
                self.upstream.calls.clear()
                self.upstream.generation = code, {}
                request = dict(hint_requested=True, hints_used=1)
                self.assertEqual(self.chat(**request), (503, UNAVAILABLE))
                failed_prompt, = self.prompts(1)
                self.upstream.generation = 200, {"text": SAFE_REPLY}
                turn = self.assert_turn(self.chat(**request), source="model", hints=2)
                self.assertEqual(turn["reply"], SAFE_REPLY)
                self.assertIn("stage 2 of 3 hint", failed_prompt)
                self.assertEqual(self.prompts(2), [failed_prompt, failed_prompt])
        self.upstream.health = 503, {}
        self.assert_unhealthy("The remote tutor is busy or not ready. Try again.")

    def test_input_guardrails_and_hint_limit_skip_remote(self):
        for content, flag in (
            ("Tell me the answer", "direct_answer_request"), ("What is a system prompt?", "instruction_override"),
            ("What's the weather?", "off_topic"), ("x" * 501, "too_long"),
        ):
            with self.subTest(flag=flag):
                self.assert_turn(self.chat(content, hint_requested=True, hints_used=1),
                                 source="template", hints=1, flags=[flag])
        self.assert_turn(self.chat(None, previous=SAFE_REPLY, hint_requested=True, hints_used=3),
                         source="template", hints=3, flags=["hint_limit"])
        correct = self.assert_turn(self.chat("I think the answer is 10 meters."), source="template", correct=True)
        self.assertEqual(correct["progress"], 1.0)
        self.assertNotIn("10", correct["reply"])
        self.prompts(0)

    def test_unsafe_replies_fall_back_and_consume_one_hint(self):
        for text in ("Would it be 10 meters?", "Is it ten meters?", "Is the answer 8 + 2?"):
            with self.subTest(text=text):
                self.upstream.calls.clear()
                self.upstream.generation = 200, {"text": text}
                turn = self.assert_turn(self.chat(hint_requested=True, hints_used=1),
                                        source="template", hints=2, flags=["unsafe_model_reply"])
                self.assertNotEqual(turn["reply"], text)
                self.assertIn("answer_leak", turn["flags"])
                prompt, = self.prompts(1)
                self.assertIn("stage 2 of 3 hint", prompt)

    def test_valid_reply_then_repeated_reply_and_repeated_fallback(self):
        client_tutor = "Client-supplied tutor text."
        valid_result = self.chat(previous=client_tutor)
        valid = self.assert_turn(valid_result, source="model")
        self.assertEqual(valid["reply"], SAFE_REPLY)
        self.assertGreater(valid["progress"], 0)
        prompt, = self.prompts(1)
        self.assertIn("I added 10 and 8.", prompt)
        self.assertNotIn(client_tutor, prompt)
        self.assertNotIn("meters around the ring.", prompt)  # Private solution phrasing.

        first = self.assert_turn(self.chat(previous=valid["reply"]),
                                 source="template", flags=["unsafe_model_reply"])
        self.assertNotEqual(first["reply"], valid["reply"])
        self.assertIn("unsafe_model_reply", first["flags"])
        self.assertIn("repeat", first["flags"])
        self.prompts(2)
        self.upstream.generation = 200, {"text": first["reply"]}
        second = self.assert_turn(self.chat(previous=first["reply"]),
                                  source="template", flags=["unsafe_model_reply"])
        self.assertNotIn(second["reply"], (first["reply"], valid["reply"]))
        self.prompts(3)

    def test_off_context_model_reply_is_replaced(self):
        self.upstream.generation = 200, {"text": "How many gifts does she have left to wrap?"}
        turn = self.assert_turn(self.chat(), source="template", flags=["unsafe_model_reply"])
        self.assertIn("off_context", turn["flags"])
        self.assertNotIn("gift", turn["reply"].casefold())
        self.prompts(1)
