"""Health check endpoint"""
from fastapi import APIRouter
from ..models import HealthResponse
from ..inference import model_inference
from ..config import settings

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Check API and model status"""
    return HealthResponse(
        status="healthy",
        model_name=settings.BASE_MODEL_NAME,
        inference_mode=model_inference.get_inference_mode(),
        adapter_loaded=model_inference.get_inference_mode() == "fine-tuned"
    )
