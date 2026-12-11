"""Health check endpoint."""
from fastapi import APIRouter

from ..inference import model_inference
from ..models import HealthResponse
from .problems import problem_count

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(status="ok", problems=problem_count(), **await model_inference.health())
