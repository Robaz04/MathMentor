"""Local backend's authenticated HTTP client for Colab inference."""
import asyncio
import json
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .config import settings


class InferenceUnavailable(Exception):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward credentials to a different URL.


class RemoteInference:
    def _request(self, path: str, timeout: float, body: dict | None) -> dict:
        base = settings.INFERENCE_URL.rstrip("/")
        token = settings.INFERENCE_TOKEN.get_secret_value()
        if not base or not token:
            raise InferenceUnavailable("Set INFERENCE_URL and INFERENCE_TOKEN in backend/.env.")
        try:
            url = urlsplit(base)
            if (
                not url.hostname or url.username or url.password or url.query or url.fragment
                or url.path or not (
                    url.scheme == "https"
                    or (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"})
                )
            ):
                raise ValueError("Not an inference origin")
            request = Request(
                base + path,
                data=json.dumps(body).encode("utf-8") if body is not None else None,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            )
            with build_opener(_NoRedirect).open(request, timeout=timeout) as response:
                raw = response.read(32769)
            if len(raw) > 32768:
                raise ValueError("Response too large")
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError("Expected JSON object")
            return result
        except HTTPError as error:
            error.close()
            if error.code in (401, 403):
                raise InferenceUnavailable("Inference authentication failed. Check INFERENCE_TOKEN.") from None
            if error.code in (429, 503):
                raise InferenceUnavailable("The remote tutor is busy or not ready. Try again.") from None
            raise InferenceUnavailable("Inference service unavailable. Check the Colab tunnel.") from None
        except TimeoutError:
            raise InferenceUnavailable("The remote tutor timed out.") from None
        except (URLError, OSError, ValueError, RecursionError, HTTPException):
            raise InferenceUnavailable("Could not reach inference. Check the Colab tunnel and URL.") from None

    async def _call(self, path: str, timeout: float, body: dict | None = None) -> dict:
        try:
            return await asyncio.wait_for(asyncio.to_thread(self._request, path, timeout, body), timeout)
        except asyncio.TimeoutError:
            raise InferenceUnavailable("The remote tutor timed out.") from None

    async def health(self) -> dict:
        try:
            data = await self._call("/health", 4)
            loaded = (
                data.get("loaded") is True and data.get("adapter_loaded") is True
                and data.get("model_mode") == "fine-tuned" and data.get("model") == settings.BASE_MODEL_NAME
            )
            return {
                "loaded": loaded, "model": settings.BASE_MODEL_NAME,
                "model_mode": "fine-tuned" if loaded else "unavailable", "adapter_loaded": loaded,
                "error": None if loaded else "The expected fine-tuned adapter is not loaded in Colab.",
            }
        except InferenceUnavailable as error:
            return {
                "loaded": False, "model": settings.BASE_MODEL_NAME,
                "model_mode": "unavailable", "adapter_loaded": False, "error": str(error),
            }

    async def generate_response(self, prompt: str) -> str:
        data = await self._call("/generate", settings.INFERENCE_TIMEOUT_SECONDS, {"prompt": prompt})
        text = data.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > 4096:
            raise InferenceUnavailable("The remote tutor returned an invalid response.")
        return text.strip()


model_inference = RemoteInference()
