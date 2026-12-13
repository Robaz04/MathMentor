"""Hybrid inference with remote primary and local fallback"""
import logging
from typing import Optional
from pathlib import Path

from .remote import RemoteInference, InferenceUnavailable
from .local import LocalInference
from ..config import settings

logger = logging.getLogger(__name__)


class HybridInference:
    """
    Hybrid inference manager:
    1. Try remote Colab inference first (fast, no local GPU needed)
    2. Fallback to local model if remote unavailable (requires GPU)
    3. Template fallback if both fail
    """
    
    def __init__(self):
        self.remote = RemoteInference()
        self.local = LocalInference()
        self.local_enabled = False
        
    def enable_local_fallback(
        self,
        base_model: str,
        adapter_path: Optional[Path] = None
    ):
        """Enable local inference as fallback"""
        logger.info("Attempting to enable local fallback...")
        success = self.local.load_model(base_model, adapter_path)
        self.local_enabled = success
        
        if success:
            logger.info("✓ Local fallback enabled")
        else:
            logger.warning("✗ Local fallback not available (transformers not installed or load failed)")
        
        return success
    
    async def health(self) -> dict:
        """Get health status of both remote and local"""
        # Check remote
        remote_health = await self.remote.health()
        
        # Check local
        local_available = self.local.is_available()
        local_mode = self.local.get_mode() if local_available else "unavailable"
        
        # Determine overall status
        if remote_health["loaded"]:
            primary = "remote"
            overall_mode = "fine-tuned (remote)"
        elif local_available:
            primary = "local"
            overall_mode = f"{local_mode} (local)"
        else:
            primary = "none"
            overall_mode = "unavailable"
        
        return {
            "loaded": remote_health["loaded"] or local_available,
            "model": settings.BASE_MODEL_NAME,
            "model_mode": overall_mode,
            "adapter_loaded": remote_health["adapter_loaded"] or (local_mode == "fine-tuned"),
            "error": None if (remote_health["loaded"] or local_available) else remote_health.get("error"),
            "primary": primary,
            "remote_available": remote_health["loaded"],
            "local_available": local_available,
            "local_device": self.local.device if local_available else None,
        }
    
    async def generate_response(self, prompt: str) -> str:
        """
        Generate response with fallback chain:
        1. Try remote Colab
        2. Fall back to local model
        3. Fall back to template
        """
        
        # Try remote first
        try:
            response = await self.remote.generate_response(prompt)
            logger.debug("Generated from remote Colab")
            return response
        except InferenceUnavailable as e:
            logger.warning(f"Remote inference unavailable: {str(e)}")
        except Exception as e:
            logger.error(f"Remote inference error: {str(e)}")
        
        # Try local fallback
        if self.local.is_available():
            try:
                response = await self.local.generate_response(prompt)
                logger.info("✓ Generated from local fallback")
                return response
            except Exception as e:
                logger.error(f"Local inference failed: {str(e)}")
        
        # Template fallback
        logger.warning("Both remote and local failed. Using template fallback.")
        return self._template_fallback()
    
    def _template_fallback(self) -> str:
        """Safe template when all inference fails"""
        return (
            "I'm here to help you work through this problem step by step. "
            "Can you tell me what you've tried so far or what part seems challenging?"
        )


# Global instance
model_inference = HybridInference()
