"""Pydantic models for request/response schemas"""
from pydantic import BaseModel, Field
from typing import Optional


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    model_name: str
    inference_mode: str  # "fine-tuned", "base", or "template-fallback"
    adapter_loaded: bool


class Problem(BaseModel):
    """Problem data (without answer/solution)"""
    id: str
    qid: str
    problem: str
    difficulty: str
    topic_name: str
    n_steps: int


class ProblemDetail(Problem):
    """Problem with answer and solution (backend only)"""
    answer: str
    answer_value: float
    solution: list[str]
    step_results: list[str]


class ProblemsResponse(BaseModel):
    """List of problems"""
    problems: list[Problem]
    count: int


class ChatMessage(BaseModel):
    """Chat message in conversation"""
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    """Chat request from frontend"""
    problem_id: str
    messages: list[ChatMessage]
    hints_used: int = 0
    hint_requested: bool = False


class ChatResponse(BaseModel):
    """Chat response to frontend"""
    reply: str
    is_correct: Optional[bool] = None
    progress: str  # "in_progress", "correct", "incorrect"
    hints_used: int
    hint_given: bool = False
