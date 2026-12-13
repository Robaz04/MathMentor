# MathMentor Backend - Hybrid Inference

Backend with hybrid inference strategy: Remote Colab primary + Local GPU fallback.

## Setup Options

### Option A: Remote Only (Recommended for laptops without GPU)
```bash
pip install -r requirements.txt
```

Set in `.env`:
```
INFERENCE_URL=https://your-tunnel-url.trycloudflare.com
INFERENCE_TOKEN=your-secret-token
ENABLE_LOCAL_FALLBACK=false
```

### Option B: Hybrid (Remote + Local Fallback)
```bash
pip install -r requirements.txt
pip install -r requirements-local.txt  # GPU dependencies
```

Set in `.env`:
```
INFERENCE_URL=https://your-tunnel-url.trycloudflare.com
INFERENCE_TOKEN=your-secret-token
ENABLE_LOCAL_FALLBACK=true
LOCAL_ADAPTER_PATH=../models/qlora_main_en_v1/epoch1_keep
```

## How It Works

**Inference Priority:**
1. **Remote Colab (Primary)** - Fast, no GPU needed, works on any laptop
2. **Local Model (Fallback)** - Auto-activates when Colab unavailable (requires GPU + transformers)
3. **Template (Last Resort)** - Safe generic responses if both fail

**Automatic Switching:**
- If Colab disconnects → automatically uses local model
- If Colab reconnects → switches back to remote
- Zero downtime, transparent to frontend

## Running

```bash
# Development
uvicorn app.main:app --reload

# Production
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Check status: `GET /health`

Response shows:
```json
{
  "model_mode": "fine-tuned (remote)" // or "(local)" if fallback active
  "primary": "remote",  // or "local" or "none"
  "remote_available": true/false,
  "local_available": true/false,
  "local_device": "cuda" // only if local enabled
}
```

## Team Usage

**Laptop with GPU (can run model locally):**
- Install both requirements files
- Set `ENABLE_LOCAL_FALLBACK=true`
- Backend works even if Colab down

**Laptop without GPU (cannot run model):**
- Install only `requirements.txt`
- Set `ENABLE_LOCAL_FALLBACK=false`
- Backend depends on Colab (lighter setup)

Both configs work with same frontend - no code changes needed!

## Troubleshooting

**Local fallback not loading:**
- Check GPU available: Run `nvidia-smi` or check CUDA in Python
- Check adapter exists: `../models/qlora_main_en_v1/epoch1_keep/`
- Check transformers installed: `pip list | grep transformers`
- Set `ENABLE_LOCAL_FALLBACK=false` to disable and use remote only

**Colab connection failed:**
- Check tunnel URL in `.env`
- Verify token matches Colab
- If local fallback enabled, it auto-switches to local

## API Endpoints

Same as before:
- `GET /health` - Server and model status
- `GET /problems` - Problem list
- `POST /chat` - Tutoring chat

No changes to API contract - hybrid inference is transparent.
