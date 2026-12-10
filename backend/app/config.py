"""Configuration settings for MathMentor backend"""
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""
    
    # API Settings
    API_TITLE: str = "MathMentor API"
    API_VERSION: str = "1.0.0"
    API_DESCRIPTION: str = "Intelligent math tutoring system backend"
    
    # CORS Settings
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    
    # Model Settings
    BASE_MODEL_NAME: str = "Qwen/Qwen2.5-Math-1.5B"
    ADAPTER_PATH: str = "../models/qlora_main_en_v1/epoch1_keep"
    USE_4BIT: bool = True
    MAX_NEW_TOKENS: int = 256
    TEMPERATURE: float = 0.7
    TOP_P: float = 0.9
    
    # Problem Bank Settings
    PROBLEM_BANK_PATH: str = "../data/problem_bank/problem_bank.json"
    
    # Inference Settings
    DEVICE: str = "cuda"  # Will fallback to cpu if cuda unavailable
    MAX_RETRIES: int = 2
    TIMEOUT_SECONDS: int = 30
    
    # Tutoring Policy
    MAX_HINTS_PER_PROBLEM: int = 3
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Get project root (backend folder)
PROJECT_ROOT = Path(__file__).parent.parent

# Initialize settings
settings = Settings()

# Resolve paths relative to project root
ADAPTER_PATH = (PROJECT_ROOT / settings.ADAPTER_PATH).resolve()
PROBLEM_BANK_PATH = (PROJECT_ROOT / settings.PROBLEM_BANK_PATH).resolve()
