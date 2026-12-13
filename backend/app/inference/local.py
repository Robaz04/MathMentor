"""Local model inference with GPU support"""
import logging
import torch
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Lazy imports for local inference
_transformers_available = False
_model = None
_tokenizer = None

try:
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel
    _transformers_available = True
except ImportError:
    logger.warning("transformers/peft not installed. Local inference unavailable.")


class LocalInference:
    """Local model inference with CUDA/CPU support"""
    
    def __init__(self):
        self.model = None
        self.tokenizer = None
        self.device = "cpu"
        self.loaded = False
        self.load_attempted = False
        
    def load_model(self, base_model: str, adapter_path: Optional[Path] = None):
        """Load model and adapter for local inference"""
        if self.load_attempted:
            return self.loaded
            
        self.load_attempted = True
        
        if not _transformers_available:
            logger.error("Cannot load local model: transformers not installed")
            return False
        
        try:
            logger.info(f"Loading local model: {base_model}")
            
            # Check CUDA
            if torch.cuda.is_available():
                self.device = "cuda"
                logger.info(f"CUDA available. Device: {torch.cuda.get_device_name(0)}")
            else:
                self.device = "cpu"
                logger.warning("CUDA not available. Using CPU (slow).")
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                base_model,
                trust_remote_code=True
            )
            
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            # Load model with quantization if CUDA available
            if self.device == "cuda":
                logger.info("Loading model with 4-bit quantization")
                bnb_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                )
                
                base = AutoModelForCausalLM.from_pretrained(
                    base_model,
                    quantization_config=bnb_config,
                    device_map="auto",
                    trust_remote_code=True,
                )
            else:
                logger.info("Loading model in full precision (CPU)")
                base = AutoModelForCausalLM.from_pretrained(
                    base_model,
                    torch_dtype=torch.float32,
                    trust_remote_code=True,
                )
                base = base.to(self.device)
            
            # Load adapter if provided
            if adapter_path and adapter_path.exists():
                logger.info(f"Loading adapter from: {adapter_path}")
                self.model = PeftModel.from_pretrained(base, str(adapter_path))
                logger.info("Fine-tuned adapter loaded")
            else:
                if adapter_path:
                    logger.warning(f"Adapter not found at {adapter_path}. Using base model.")
                self.model = base
            
            self.model.eval()
            self.loaded = True
            logger.info(f"Local model loaded successfully. Device: {self.device}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load local model: {str(e)}")
            self.model = None
            self.tokenizer = None
            self.loaded = False
            return False
    
    async def generate_response(
        self,
        prompt: str,
        max_new_tokens: int = 256,
        temperature: float = 0.7,
        top_p: float = 0.9,
    ) -> str:
        """Generate response from local model"""
        
        if not self.loaded or not self.model or not self.tokenizer:
            raise RuntimeError("Local model not loaded")
        
        try:
            # Tokenize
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
            
            # Decode only generated part
            generated_tokens = outputs[0][inputs['input_ids'].shape[1]:]
            response = self.tokenizer.decode(generated_tokens, skip_special_tokens=True)
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"Local generation failed: {str(e)}")
            raise RuntimeError(f"Local inference failed: {str(e)}")
    
    def is_available(self) -> bool:
        """Check if local inference is available"""
        return self.loaded and self.model is not None
    
    def get_mode(self) -> str:
        """Get inference mode"""
        if not self.loaded:
            return "unavailable"
        # Check if it's a PeftModel (has adapter)
        try:
            from peft import PeftModel
            if isinstance(self.model, PeftModel):
                return "fine-tuned"
        except ImportError:
            pass
        return "base"
