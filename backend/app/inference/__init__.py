"""Inference module with remote and local fallback"""
from .hybrid import InferenceUnavailable, model_inference

__all__ = ["InferenceUnavailable", "model_inference"]