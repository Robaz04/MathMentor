"""Model loading and inference logic"""
import torch
import logging
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel
from typing import Optional
from .config import settings, ADAPTER_PATH

logger = logging.getLogger(__name__)


class ModelInference:
    """Handles model loading and text generation"""
    
    def __init__(self):
        self.model = None
        self.tokenizer = None
        self.inference_mode = "uninitialized"
        self.device = "cpu"
        
    def load_model(self):
        """Load base model and adapter"""
        try:
            logger.info(f"Loading model: {settings.BASE_MODEL_NAME}")
            
            # Check CUDA availability
            if torch.cuda.is_available() and settings.DEVICE == "cuda":
                self.device = "cuda"
                logger.info(f"CUDA available. Device: {torch.cuda.get_device_name(0)}")
            else:
                self.device = "cpu"
                logger.warning("CUDA not available. Using CPU.")
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                settings.BASE_MODEL_NAME,
                trust_remote_code=True
            )
            
            # Ensure pad token is set
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            # Configure quantization if using 4-bit
            if settings.USE_4BIT and self.device == "cuda":
                logger.info("Loading model with 4-bit quantization")
                bnb_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                )
                
                # Load base model
                base_model = AutoModelForCausalLM.from_pretrained(
                    settings.BASE_MODEL_NAME,
                    quantization_config=bnb_config,
                    device_map="auto",
                    trust_remote_code=True,
                )
            else:
                logger.info("Loading model in full precision")
                base_model = AutoModelForCausalLM.from_pretrained(
                    settings.BASE_MODEL_NAME,
                    torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                    device_map="auto" if self.device == "cuda" else None,
                    trust_remote_code=True,
                )
                if self.device == "cpu":
                    base_model = base_model.to(self.device)
            
            # Try to load adapter
            if ADAPTER_PATH.exists():
                logger.info(f"Loading adapter from: {ADAPTER_PATH}")
                self.model = PeftModel.from_pretrained(base_model, str(ADAPTER_PATH))
                self.inference_mode = "fine-tuned"
                logger.info("Fine-tuned adapter loaded successfully")
            else:
                logger.warning(f"Adapter not found at {ADAPTER_PATH}. Using base model.")
                self.model = base_model
                self.inference_mode = "base"
            
            # Set to evaluation mode
            self.model.eval()
            
            logger.info(f"Model loaded successfully. Mode: {self.inference_mode}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load model: {str(e)}")
            self.inference_mode = "template-fallback"
            return False
    
    def generate_response(
        self,
        prompt: str,
        max_new_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
    ) -> str:
        """Generate response from model"""
        
        if self.inference_mode == "template-fallback":
            return self._template_fallback()
        
        try:
            # Use defaults from settings if not provided
            max_new_tokens = max_new_tokens or settings.MAX_NEW_TOKENS
            temperature = temperature or settings.TEMPERATURE
            top_p = top_p or settings.TOP_P
            
            # Tokenize input
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=2048
            )
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Generate
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=max_new_tokens,
                    temperature=temperature,
                    top_p=top_p,
                    do_sample=True,
                    pad_token_id=self.tokenizer.pad_token_id,
                    eos_token_id=self.tokenizer.eos_token_id,
                )
            
            # Decode only the generated part
            generated_tokens = outputs[0][inputs['input_ids'].shape[1]:]
            response = self.tokenizer.decode(generated_tokens, skip_special_tokens=True)
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"Generation failed: {str(e)}")
            return self._template_fallback()
    
    def _template_fallback(self) -> str:
        """Safe template fallback when model is unavailable"""
        return (
            "I'm here to help you work through this problem step by step. "
            "Can you tell me what you've tried so far or what part seems challenging?"
        )
    
    def is_loaded(self) -> bool:
        """Check if model is loaded"""
        return self.model is not None and self.tokenizer is not None
    
    def get_inference_mode(self) -> str:
        """Get current inference mode"""
        return self.inference_mode


# Global model instance
model_inference = ModelInference()
