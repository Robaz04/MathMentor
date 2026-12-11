"""CPU-only API check: python colab/test_inference_server.py (requires httpx)."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

from starlette.testclient import TestClient

import inference_server as server


def check_api():
    token = "x" * 43
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"prompt": "<|im_start|>assistant\n"}
    started, finish = Event(), Event()

    def fake_generate(bundle, prompt):
        assert prompt == payload["prompt"]
        started.set()
        assert finish.wait(5)
        return "Try counting on."

    with patch.dict(os.environ, INFERENCE_TOKEN=token):
        with patch.object(server, "load_model", side_effect=server.ModelLoadError("Adapter config or weights missing")):
            with TestClient(server.app) as client:
                health = client.get("/health", headers=headers).json()
                assert not health["loaded"] and not health["adapter_loaded"] and health["error"]
                assert client.post("/generate", headers=headers, json=payload).status_code == 503

        with patch.object(server, "load_model", return_value=object()), patch.object(server, "generate_text", fake_generate):
            with TestClient(server.app) as client, ThreadPoolExecutor() as pool:
                assert client.get("/health").status_code == 401
                assert client.post("/generate", json=payload).status_code == 401
                assert client.get("/health", headers=headers).json() == {
                    "loaded": True, "model": server.BASE_MODEL, "model_mode": "fine-tuned",
                    "adapter_loaded": True, "error": None,
                }
                assert client.post("/generate", headers=headers, json={"prompt": 123}).status_code == 400
                assert client.post("/generate", headers=headers, content=b"a" * 65537).status_code == 413
                first = pool.submit(client.post, "/generate", headers=headers, json=payload)
                try:
                    assert started.wait(5)
                    assert client.post("/generate", headers=headers, json=payload).status_code == 503
                finally:
                    finish.set()
                assert first.result(timeout=5).json() == {"text": "Try counting on."}


if __name__ == "__main__":
    check_api()
    print("API check passed")
