"""Run `python inference_check.py` from backend/; no GPU required."""
import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from pydantic import SecretStr

from app.config import settings
from app.inference import InferenceUnavailable, model_inference


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body=None):
        self.send_response(status)
        self.end_headers()
        if body:
            self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        assert self.path == "/health"
        if self.headers.get("Authorization") != "Bearer test-token":
            self.reply(401)
            return
        self.reply(200, {"model": settings.BASE_MODEL_NAME, "model_mode": "fine-tuned",
                         "adapter_loaded": True, "loaded": True})

    def do_POST(self):
        assert self.path == "/generate"
        assert self.headers["Authorization"] == "Bearer test-token"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert body == {"prompt": "sample"}
        self.reply(200, {"text": "What do we know?"})


async def check():
    with ThreadingHTTPServer(("127.0.0.1", 0), Stub) as stub:
        worker = Thread(target=stub.serve_forever, daemon=True)
        worker.start()
        settings.INFERENCE_URL = f"http://127.0.0.1:{stub.server_port}"
        settings.INFERENCE_TOKEN = SecretStr("test-token")
        try:
            assert (await model_inference.health())["loaded"]
            assert await model_inference.generate_response("sample") == "What do we know?"
            settings.INFERENCE_TOKEN = SecretStr("wrong-token")
            health = await model_inference.health()
            assert not health["loaded"] and "authentication" in health["error"]
            settings.INFERENCE_URL = "http://example.org"
            try:
                await model_inference.generate_response("sample")
            except InferenceUnavailable:
                pass
            else:
                raise AssertionError("Non-loopback HTTP must be rejected before sending credentials")
        finally:
            stub.shutdown()
            worker.join()


if __name__ == "__main__":
    asyncio.run(check())
    print("Remote inference HTTP checks passed.")
