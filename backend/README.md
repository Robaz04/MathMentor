# MathMentor Backend

FastAPI backend for the MathMentor intelligent tutoring system.

## Setup

### Prerequisites
- Python 3.10+
- CUDA-capable GPU (recommended) or CPU
- Trained model adapter at `../models/qlora_main_en_v1/epoch1_keep`
- Problem bank at `../data/problem_bank/problem_bank.json`

### Installation

1. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure environment (optional):
```bash
cp .env.example .env
# Edit .env if needed
```

## Running the Server

### Development mode:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Production mode:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
```

The API will be available at:
- API: http://localhost:8000
- Interactive docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## API Endpoints

### Health Check
- `GET /health` - Check server and model status

### Problems
- `GET /problems?difficulty={Easy|Medium|Hard}` - Get list of problems
- `GET /problems/{problem_id}` - Get specific problem

### Chat
- `POST /chat` - Send tutoring chat message

## Project Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI app and startup
│   ├── config.py         # Settings and configuration
│   ├── inference.py      # Model loading and generation
│   ├── models.py         # Pydantic schemas
│   └── routes/
│       ├── __init__.py
│       ├── health.py     # Health endpoint
│       ├── problems.py   # Problem bank endpoints
│       └── chat.py       # Tutoring chat endpoint
├── requirements.txt
├── .env.example
└── README.md
```

## Configuration

Key settings in `config.py`:

- `BASE_MODEL_NAME`: Hugging Face model identifier
- `ADAPTER_PATH`: Path to fine-tuned adapter
- `USE_4BIT`: Enable 4-bit quantization
- `MAX_NEW_TOKENS`: Maximum tokens to generate
- `TEMPERATURE`: Sampling temperature
- `PROBLEM_BANK_PATH`: Path to problem bank JSON

## Model Inference Modes

1. **fine-tuned**: Using base model + adapter (preferred)
2. **base**: Using base model only (if adapter not found)
3. **template-fallback**: Safe template responses (if model fails to load)

Check current mode via `GET /health`.

## Security Notes

- Problem answers and solutions are never sent to the frontend
- All tutoring logic and answer checking happens server-side
- CORS is configured for localhost:5173 (React dev server)

## Troubleshooting

### CUDA Out of Memory
- Enable 4-bit quantization: `USE_4BIT=true`
- Reduce `MAX_NEW_TOKENS`
- Use CPU: `DEVICE=cpu`

### Model Not Loading
- Check adapter path exists
- Verify base model can be downloaded from Hugging Face
- Check logs for specific errors

### Slow Inference
- Ensure CUDA is available and enabled
- Use GPU with sufficient VRAM (8GB+ recommended)
- Reduce MAX_NEW_TOKENS if needed
