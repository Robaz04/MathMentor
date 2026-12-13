"""Configuration settings for MathMentor backend"""
from pathlib import Path
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings"""
    
    # API Settings
    API_TITLE: str = "MathMentor API"
    API_VERSION: str = "1.0.0"
    API_DESCRIPTION: str = "Intelligent math tutoring system backend"
    
    # CORS Settings
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    
    BASE_MODEL_NAME: str = "Qwen/Qwen2.5-Math-1.5B"
    PROBLEM_BANK_PATH: str = "../data/problem_bank/problem_bank.json"

    # Remote Colab Inference (Primary)
    INFERENCE_URL: str = ""
    INFERENCE_TOKEN: SecretStr = SecretStr("")
    INFERENCE_TIMEOUT_SECONDS: float = Field(default=45, gt=0, le=55)
    
    # Local Inference Fallback
    ENABLE_LOCAL_FALLBACK: bool = True
    LOCAL_ADAPTER_PATH: str = "../models/qlora_main_en_v1/epoch1_keep"

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[1] / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


# Get project root (backend folder)
PROJECT_ROOT = Path(__file__).parent.parent

# Initialize settings
settings = Settings()

# Resolve paths relative to backend/
PROBLEM_BANK_PATH = (PROJECT_ROOT / settings.PROBLEM_BANK_PATH).resolve()
LOCAL_ADAPTER_PATH = (PROJECT_ROOT / settings.LOCAL_ADAPTER_PATH).resolve()
