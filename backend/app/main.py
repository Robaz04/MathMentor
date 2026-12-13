"""MathMentor FastAPI Application"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings, LOCAL_ADAPTER_PATH
from .inference import model_inference
from .routes import health, problems, chat

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    logger.info("Starting MathMentor API...")
    
    # Load problem bank
    problems.load_problem_bank()
    
    # Enable local fallback if configured
    if settings.ENABLE_LOCAL_FALLBACK:
        logger.info("Enabling local inference fallback...")
        model_inference.enable_local_fallback(
            base_model=settings.BASE_MODEL_NAME,
            adapter_path=LOCAL_ADAPTER_PATH
        )
    else:
        logger.info("Local fallback disabled in config")
    
    # Check initial health
    health_status = await model_inference.health()
    logger.info(f"Inference status: {health_status['model_mode']} (primary: {health_status.get('primary', 'unknown')})")
    
    yield
    
    # Shutdown
    logger.info("Shutting down MathMentor API...")


# Create FastAPI app
app = FastAPI(
    title=settings.API_TITLE,
    version=settings.API_VERSION,
    description=settings.API_DESCRIPTION,
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, tags=["Health"])
app.include_router(problems.router, tags=["Problems"])
app.include_router(chat.router, tags=["Chat"])


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "MathMentor API",
        "version": settings.API_VERSION,
        "docs": "/docs"
    }
