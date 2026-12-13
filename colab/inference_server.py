"""Single-GPU inference origin for MathMentor's local gateway."""

import asyncio
import hmac
import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse
from starlette.routing import Route

BASE_MODEL = "Qwen/Qwen2.5-Math-1.5B"
MAX_BODY_BYTES = 64 * 1024
MAX_PROMPT_CHARS = 16_000
MAX_INPUT_TOKENS = 2048
MAX_NEW_TOKENS = 128


class ModelLoadError(Exception):
    """Startup errors safe to return to an authenticated caller."""


def load_model():
    adapter_dir = Path(os.environ.get("INFERENCE_ADAPTER_DIR", "adapter")).resolve()
    config_file = adapter_dir / "adapter_config.json"
    if not config_file.is_file() or not (adapter_dir / "adapter_model.safetensors").is_file():
        raise ModelLoadError("Adapter config or weights missing")
    config = json.loads(config_file.read_text(encoding="utf-8"))
    if config.get("base_model_name_or_path") != BASE_MODEL or config.get("peft_type") != "LORA":
        raise ModelLoadError("Incompatible adapter checkpoint")

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    if not torch.cuda.is_available():
        raise ModelLoadError("CUDA GPU required")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported(including_emulation=False) else torch.float16
    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=dtype,
    )
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    base = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL, quantization_config=quantization, device_map={"": 0}, use_safetensors=True,
    )
    model = PeftModel.from_pretrained(
        base, str(adapter_dir), is_trainable=False, strict_adapter_check="error",
    ).eval()
    return tokenizer, model


@asynccontextmanager
async def lifespan(app):
    token = os.environ.get("INFERENCE_TOKEN", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,}", token):
        raise RuntimeError("Set INFERENCE_TOKEN with secrets.token_urlsafe(32)")
    app.state.auth = token.encode("ascii")
    app.state.generation = Lock()
    app.state.model = None
    app.state.error = None
    try:
        app.state.model = load_model()
    except ModelLoadError as exc:
        app.state.error = str(exc)
    except Exception:
        app.state.error = "Model or adapter failed to load"
    yield


def authorized(request):
    headers = request.headers.getlist("authorization")
    if len(headers) != 1:
        return False
    scheme, _, token = headers[0].partition(" ")
    return scheme.lower() == "bearer" and hmac.compare_digest(token.encode("latin-1"), request.app.state.auth)


def error(status, detail):
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse({"detail": detail}, status_code=status, headers=headers)


async def health(request: Request):
    if not authorized(request):
        return error(401, "Unauthorized")
    state = request.app.state
    loaded = state.model is not None
    return JSONResponse({
        "loaded": loaded, "model": BASE_MODEL, "model_mode": "fine-tuned",
        "adapter_loaded": loaded, "error": state.error,
    })


def generate_text(bundle, prompt):
    import torch

    tokenizer, model = bundle
    # Gateway sends complete ChatML. Don't add special tokens or silently truncate it.
    inputs = tokenizer(prompt, add_special_tokens=False, return_tensors="pt")
    length = inputs["input_ids"].shape[-1]
    if not 0 < length <= MAX_INPUT_TOKENS:
        return None
    inputs = inputs.to(model.device)
    stop_ids = [tokenizer.eos_token_id, tokenizer.convert_tokens_to_ids("<|im_end|>")]
    with torch.inference_mode():
        output = model.generate(
            **inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False, repetition_penalty=1.1,
            eos_token_id=stop_ids, pad_token_id=tokenizer.eos_token_id,
        )
    return tokenizer.decode(output[0, length:], skip_special_tokens=True).strip()


async def generate(request: Request):
    if not authorized(request):
        return error(401, "Unauthorized")
    state = request.app.state
    if state.model is None:
        return error(503, "Model unavailable")
    if state.generation.locked():
        return error(503, "Model busy")

    body = bytearray()
    try:
        async with asyncio.timeout(5):
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BODY_BYTES:
                    return error(413, "Input too large")
                body.extend(chunk)
        data = json.loads(body.decode("utf-8"))
        prompt = data.get("prompt") if isinstance(data, dict) else None
        if not isinstance(prompt, str) or not prompt.strip():
            return error(400, "Invalid prompt")
        if len(prompt) > MAX_PROMPT_CHARS:
            return error(413, "Input too large")
        prompt.encode("utf-8")  # Reject unpaired surrogates from escaped JSON.
    except (ValueError, RecursionError, ClientDisconnect):
        return error(400, "Invalid request")
    except TimeoutError:
        return error(408, "Request timeout")

    return await run_in_threadpool(generate_response, state, prompt)


def generate_response(state, prompt):
    # ponytail: one process, one GPU. Use a dedicated model service for multi-worker serving.
    if not state.generation.acquire(blocking=False):
        return error(503, "Model busy")
    try:
        text = generate_text(state.model, prompt)
        if text is None:
            return error(413, "Input too large")
        if not text:
            return error(503, "Generation unavailable")
        return JSONResponse({"text": text})
    except Exception:
        return error(503, "Generation unavailable")
    finally:
        state.generation.release()


app = Starlette(routes=[Route("/health", health), Route("/generate", generate, methods=["POST"])], lifespan=lifespan)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8001, workers=1, access_log=False, proxy_headers=False, ws="none")
