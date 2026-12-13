"""Chromium SIT: Vite -> FastAPI -> authenticated HTTP loopback inference stub."""
import json
import os
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import socket
import subprocess
import sys
from tempfile import TemporaryFile
from threading import Thread
from time import monotonic, sleep
import unittest
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
LOOPBACK = "127.0.0.1"
TOKEN = "browser-sit-local-only"
MODEL = "browser-sit-model"
BANK = ROOT / "data/problem_bank/problem_bank.json"
TOPIC = "Everyday Math"
RETRY_MESSAGE = "I am checking my math steps."
MODEL_REPLY = "Which step would you try next?"
HINTS = (
    "Which quantities would you start with?",
    "Which quantities could you combine?",
    "How would you write an expression?",
)


def origin(port):
    return f"http://{LOOPBACK}:{port}"


class InferenceStub(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass  # Never log request headers or prompts.

    def respond(self, status, body):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self.respond(401, {})
        if self.path != "/health":
            return self.respond(404, {})
        self.respond(200, {"loaded": True, "adapter_loaded": True, "model_mode": "fine-tuned", "model": MODEL})

    def do_POST(self):
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self.respond(401, {})
        if self.path != "/generate":
            return self.respond(404, {})
        prompt = json.loads(self.rfile.read(int(self.headers["Content-Length"])))['prompt']
        if RETRY_MESSAGE in prompt and not self.server.failed_once:
            self.server.failed_once = True
            return self.respond(503, {})
        stage = re.search(r"Give a stage ([1-3]) of 3 hint\b", prompt)
        self.respond(200, {"text": HINTS[int(stage[1]) - 1] if stage else MODEL_REPLY})


def free_ports():
    # ponytail: release both reservations before launch; strict binds fail on a collision. Retry run if occupied.
    with socket.socket() as frontend, socket.socket() as api:
        for sock in (frontend, api):
            sock.bind((LOOPBACK, 0))
        return frontend.getsockname()[1], api.getsockname()[1]


def start(stack, command, cwd, url, overrides):
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("VITE_")}
    env.update({"NO_PROXY": LOOPBACK, "no_proxy": LOOPBACK, **overrides})
    log = stack.enter_context(TemporaryFile(mode="w+b"))
    process = stack.enter_context(subprocess.Popen(command, cwd=cwd, env=env, stdout=log, stderr=log))
    stack.callback(stop, process)
    deadline = monotonic() + 20
    while monotonic() < deadline and process.poll() is None:
        try:
            with urlopen(url, timeout=0.5):
                return
        except (URLError, TimeoutError):
            sleep(0.1)
    log.seek(0)
    raise RuntimeError(f"Server not ready at {url} (exit {process.poll()}):\n{log.read().decode(errors='replace')}")


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


class BrowserSIT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        stub = stack.enter_context(ThreadingHTTPServer((LOOPBACK, 0), InferenceStub))
        stub.failed_once = False
        thread = Thread(target=stub.serve_forever, daemon=True)
        thread.start()
        stack.callback(thread.join)
        stack.callback(stub.shutdown)
        frontend_port, api_port = free_ports()
        cls.frontend, cls.api = origin(frontend_port), origin(api_port)
        start(stack, [sys.executable, "-m", "uvicorn", "app.main:app", "--host", LOOPBACK, "--port", str(api_port)],
              ROOT / "backend", cls.api + "/health", {
                  "INFERENCE_URL": origin(stub.server_port), "INFERENCE_TOKEN": TOKEN,
                  "BASE_MODEL_NAME": MODEL, "INFERENCE_TIMEOUT_SECONDS": "5",
                  "PROBLEM_BANK_PATH": str(BANK), "CORS_ORIGINS": json.dumps([cls.frontend]),
              })
        start(stack, ["node", "--input-type=module", "-e",
                      "import {createServer} from 'vite'; "
                      f"await (await createServer({{envFile:false,server:{{host:'{LOOPBACK}',"
                      f"port:{frontend_port},strictPort:true}}}})).listen()"],
              ROOT / "frontend", cls.frontend, {"VITE_API_URL": cls.api, "VITE_USE_MOCK": "false"})
        print(f"SIT origins: Vite {cls.frontend}, FastAPI {cls.api}, inference {origin(stub.server_port)}", flush=True)
        cls.browser = stack.enter_context(sync_playwright()).chromium.launch()
        stack.callback(cls.browser.close)
        cls.problems = {
            " ".join(item["problem"].split()): item
            for item in json.loads(BANK.read_text(encoding="utf-8"))
            if item["topic_name"] == TOPIC and item["difficulty"] == "Easy"
        }
        cls.answers = {text: format(item["answer_value"], "g") for text, item in cls.problems.items()}

    def begin(self, **options):
        context = self.browser.new_context(**options)
        self.addCleanup(context.close)
        allowed = (self.frontend + "/", self.api + "/")
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(allowed) else route.abort())
        self.page = context.new_page()
        self.page.set_default_timeout(5_000)
        errors = []
        self.page.on("pageerror", lambda error: errors.append(str(error)))
        self.addCleanup(lambda: self.assertEqual(errors, [], "Uncaught browser errors"))
        with self.page.expect_response(self.api + "/health") as health:
            self.page.goto(self.frontend)
        self.assertEqual(health.value.status, 200)
        self.assertTrue(health.value.json()["loaded"])
        self.assertEqual(health.value.json()["model"], MODEL)
        self.page.get_by_label("What should we call you?").fill("SIT Learner")
        self.button("Start").click()
        self.page.get_by_role("radio", name=re.compile(re.escape(TOPIC))).check()
        self.page.get_by_role("radio", name=re.compile(r"^Easy\b")).check()
        expect(self.page.get_by_text(f"{TOPIC} · Easy · 3 problems", exact=True)).to_be_visible()
        with self.page.expect_response(self.api + "/problems?topic=everyday&difficulty=Easy") as problems:
            self.button("Start Learning").click()
        self.assertGreater(problems.value.json()["count"], 3)
        self.round(1)
        self.message = self.page.get_by_role("textbox", name="Your message")
        self.log = self.page.get_by_role("log", name="Tutor conversation")
        self.problem = self.page.locator(".problem-text")

    def button(self, text):
        return self.page.get_by_role("button", name=text, exact=True)

    def round(self, number):
        expect(self.page.get_by_role("heading", name=f"Problem {number} of 3", exact=True)).to_be_visible()

    def chat(self, action, status=200):
        with self.page.expect_response(self.api + "/chat") as pending:
            action()
        response = pending.value
        self.assertEqual(response.status, status)
        reply = response.json()
        if status == 200:
            expect(self.log.locator(".chat-bubble").last).to_have_text(reply["reply"])
        return response.request.post_data_json, reply

    def solve(self, score):
        self.message.fill(self.answers[" ".join(self.problem.inner_text().split())])
        _, reply = self.chat(lambda: self.message.press("Enter"))
        self.assertTrue(reply["is_correct"])
        expect(self.page.get_by_role("heading", name="Nice work!", exact=True)).to_be_visible()
        expect(self.page.get_by_text(f"Score: {score}/100", exact=False)).to_be_visible()

    def skip(self):
        self.button("Skip problem").click()
        self.page.get_by_role("dialog", name="Skip this problem?").get_by_role("button", name="Skip problem").click()
        expect(self.page.get_by_role("heading", name="Problem skipped")).to_be_visible()
        expect(self.page.get_by_text("Score: 0/100", exact=False)).to_be_visible()

    def summary(self, title, score, solved, skipped, hints):
        expect(self.page).to_have_url(self.frontend + "/summary")
        expect(self.page.get_by_role("heading", name=title, exact=True)).to_be_visible()
        expect(self.page.get_by_role("img", name=f"Score: {score} out of 100")).to_be_visible()
        for label, value in (("Solved", solved), ("Skipped", skipped), ("Hints used", hints)):
            card = self.page.locator(".stat").filter(has=self.page.get_by_text(label, exact=True))
            expect(card.locator(".stat-value")).to_have_text(value)
        return self.page.get_by_role("region", name="Review your problems").locator("details.accordion")

    def test_full_session_hints_and_transcript(self):
        self.begin()
        seen = set()
        for round_number in range(1, 4):
            self.round(round_number)
            seen.add(self.problem.inner_text())
            if round_number == 1:
                for index, text in enumerate(HINTS, 1):
                    request, reply = self.chat(self.button("Get a hint").click)
                    self.assertTrue(request["hint_requested"])
                    self.assertEqual(request["hints_used"], index - 1)
                    self.assertEqual((reply["source"], reply["hints_used"], reply["reply"]), ("model", index, text))
                    expect(self.log.get_by_text(f"Hint {index}/3", exact=True)).to_be_visible()
                    expect(self.page.get_by_text(f"Hints left: {3 - index}", exact=True)).to_be_visible()
                expect(self.button("Get a hint")).to_be_disabled()
                self.solve(55)
            elif round_number % 2:
                self.solve(100)
            else:
                self.skip()
            self.button("Next problem" if round_number < 3 else "See summary").click()
        self.assertEqual(len(seen), 3)
        reviews = self.summary("Session complete!", 52, "2/3", "1", "3")
        expect(reviews).to_have_count(3)
        first = reviews.first
        transcript = first.locator("details.transcript")
        transcript_toggle = transcript.locator(":scope > summary")
        expect(self.page.locator("details.accordion[open]")).to_have_count(0)
        first.locator(":scope > summary").press("Enter")
        expect(transcript_toggle).to_be_visible()
        expect(transcript.locator(".chat-bubble").first).to_be_hidden()
        transcript_toggle.press("Enter")
        for text in (*HINTS, "Nice work! You got it. Checking what each number represents is a good way to make sure your calculation answers the question."):
            expect(transcript.get_by_text(text, exact=True)).to_be_visible()
        expect(transcript.locator(".student .chat-bubble")).to_have_text(self.answers[" ".join(first.locator(".accordion-body > p").inner_text().split())])
        transcript_toggle.press("Enter")
        expect(transcript.locator(".chat-bubble").first).to_be_hidden()
        expect(reviews.nth(1).locator(":scope > summary")).to_contain_text("Skipped")
        self.page.reload()
        self.summary("Session complete!", 52, "2/3", "1", "3")
        self.button("Finish").click()
        expect(self.page).to_have_url(self.frontend + "/")
        expect(self.page.get_by_role("heading", name="Welcome back, SIT Learner!")).to_be_visible()
        self.page.goto(self.frontend + "/summary")
        expect(self.page).to_have_url(self.frontend + "/topics")

    def test_pending_turn_retry_partial_summary_and_resume(self):
        self.begin()
        self.message.fill(RETRY_MESSAGE)
        sent, _ = self.chat(lambda: self.message.press("Enter"), status=503)
        expect(self.log.get_by_role("alert")).to_have_text("The tutor is not ready yet")
        self.page.reload()
        self.round(1)
        expect(self.log.get_by_role("alert")).to_have_text("This turn did not finish. Retry to keep going.")
        expect(self.message).to_be_disabled()
        retried, reply = self.chat(self.button("Retry").click)
        self.assertEqual(retried, sent)
        self.assertEqual(reply["source"], "model")
        expect(self.log.get_by_text(MODEL_REPLY, exact=True)).to_be_visible()
        expect(self.log.get_by_text(RETRY_MESSAGE, exact=True)).to_have_count(1)
        expect(self.log.get_by_role("alert")).to_have_count(0)
        self.solve(100)
        self.button("Next problem").click()
        self.round(2)
        self.button("Exit").click()
        self.page.get_by_role("dialog", name="Exit practice?").get_by_role("button", name="Exit practice").click()
        reviews = self.summary("Session so far", 100, "1/3", "0", "0")
        expect(reviews.nth(1).locator(":scope > summary")).to_contain_text("In progress")
        expect(reviews.nth(2).locator(":scope > summary")).to_contain_text("Not started")
        self.page.get_by_role("link", name="MathMentor").click()
        self.page.get_by_role("link", name="Continue", exact=True).click()
        self.round(2)

    def test_worked_solution_is_opt_in_and_keeps_round_active(self):
        self.begin()
        problem = self.problems[" ".join(self.problem.inner_text().split())]
        url = f"{self.api}/problems/{problem['id']}/solution"
        solution_requests = []
        self.page.on("request", lambda request: solution_requests.append(request.post_data_json) if request.url == url else None)
        view = self.button("View solution")
        dialog = self.page.get_by_role("dialog", name="Worked solution")
        expect(view).to_have_count(0)
        self.message.fill("Is that my next step?")
        _, reply = self.chat(lambda: self.message.press("Enter"))
        self.assertIsNone(reply["solution_ticket"])
        expect(view).to_have_count(0)

        self.message.fill(f"My answer is {int(problem['answer_value']) + 10000}.")
        _, wrong = self.chat(lambda: self.message.press("Enter"))
        self.assertEqual(wrong["attempt_status"], "incorrect")
        self.assertFalse(wrong["is_correct"])
        self.assertTrue(wrong["solution_ticket"])
        expect(view).to_be_visible()
        expect(dialog).to_have_count(0)
        self.message.fill("Can you explain that?")
        _, followup = self.chat(lambda: self.message.press("Enter"))
        self.assertIsNone(followup["solution_ticket"])
        self.page.reload()
        expect(view).to_be_visible()
        expect(dialog).to_have_count(0)
        self.assertEqual(solution_requests, [])

        stored_round = "JSON.parse(localStorage.mm_session).problems[0]"
        before = self.page.evaluate(stored_round)
        self.assertEqual((before["status"], before["score"]), ("active", None))
        self.page.route(url, lambda route: route.abort())
        view.press("Enter")
        expect(dialog.get_by_role("alert")).to_have_text("Could not load the solution. Try again.")
        self.page.unroute(url)
        with self.page.expect_response(url) as pending:
            dialog.get_by_role("button", name="Retry").click()
        self.assertEqual(pending.value.status, 200)
        self.assertEqual(solution_requests, [{"ticket": wrong["solution_ticket"]}] * 2)
        self.assertEqual(pending.value.json(), {"answer": problem["answer"], "steps": problem["solution"]})
        expect(dialog.get_by_role("listitem")).to_have_text(problem["solution"][:-1])
        expect(dialog.get_by_text(f"Answer: {problem['answer']}", exact=True)).to_be_visible()
        self.page.keyboard.press("Escape")
        expect(dialog).to_have_count(0)
        expect(view).to_be_focused()
        expect(self.message).to_be_enabled()
        self.assertEqual(self.page.evaluate(stored_round), before)

        self.page.route(url, lambda route: route.fulfill(status=403, json={}))
        view.click()
        expect(dialog.get_by_role("alert")).to_contain_text("Submit another answer")
        dialog.get_by_role("button", name="Close dialog").click()
        self.page.unroute(url)
        self.solve(95)  # Fourth student message costs five points; opening solutions costs nothing.
        solved = self.page.evaluate(stored_round)
        expect(dialog).to_have_count(0)
        with self.page.expect_response(url) as pending:
            view.click()
        self.assertEqual(pending.value.status, 200)
        self.assertEqual(pending.value.request.post_data_json, {"ticket": solved["solutionTicket"]})
        expect(dialog.get_by_text(f"Answer: {problem['answer']}", exact=True)).to_be_visible()
        dialog.get_by_role("button", name="Close dialog").click()
        self.assertEqual(self.page.evaluate(stored_round), solved)
        self.button("Next problem").click()
        self.round(2)
        expect(view).to_have_count(0)

    def test_mobile_viewport_and_keyboard(self):
        self.begin(viewport={"width": 360, "height": 844}, is_mobile=True, has_touch=True)
        for width in (360, 768, 1280):
            with self.subTest(width=width):
                self.page.set_viewport_size({"width": width, "height": 844})
                problem = self.page.locator(".problem-panel").bounding_box()
                chat = self.page.locator(".chat-panel").bounding_box()
                self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
                if width == 1280:
                    self.assertGreaterEqual(chat["x"], problem["x"] + problem["width"])
                    expect(self.button("Hide problem")).to_be_hidden()
                else:
                    self.assertGreaterEqual(chat["y"], problem["y"] + problem["height"])
                    expect(self.button("Hide problem")).to_be_visible()
        self.page.set_viewport_size({"width": 360, "height": 844})
        self.button("Hide problem").press("Enter")
        expect(self.problem).to_be_hidden()
        expect(self.button("Show problem")).to_have_attribute("aria-expanded", "false")
        self.button("Show problem").press("Space")
        expect(self.problem).to_be_visible()
        skip = self.button("Skip problem")
        skip.press("Enter")
        dialog = self.page.get_by_role("dialog", name="Skip this problem?")
        expect(dialog.get_by_role("button", name="Close dialog")).to_be_focused()
        self.page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(skip).to_be_focused()
        first_line, second_line = "I am thinking about the quantities.", "I can start with the total."
        self.message.fill(first_line)
        self.message.press("Shift+Enter")
        self.message.press_sequentially(second_line)
        message = f"{first_line}\n{second_line}"
        expect(self.message).to_have_value(message)
        expect(self.log.get_by_text(first_line, exact=False)).to_have_count(0)
        sent, reply = self.chat(lambda: self.message.press("Enter"))
        self.assertEqual(sent["messages"][-1]["content"], message)
        self.assertEqual(reply["source"], "model")
        expect(self.log.get_by_text(MODEL_REPLY, exact=True)).to_be_visible()
        expect(self.message).to_have_value("")


if __name__ == "__main__":
    unittest.main(verbosity=2)
