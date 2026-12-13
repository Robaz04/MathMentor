"""Request, public response, and private problem schemas."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

MAX_STUDENT_CHARS = 500
MAX_HINTS = 3


class HealthResponse(BaseModel):
    status: str
    model_mode: str
    model: str
    loaded: bool
    error: str | None
    problems: int
    adapter_loaded: bool


class Problem(BaseModel):
    id: str
    topic: str
    topic_name: str
    difficulty: Literal["Easy", "Medium", "Hard"]
    n_steps: int
    problem: str
    opener: str = "Hi! Read the problem carefully, then tell me how you would start solving it."


class ProblemDetail(Problem):
    """Private bank record; project to Problem before returning it."""
    qid: str
    answer: str
    answer_value: float
    solution: list[str]
    step_results: list[str]


class ProblemsResponse(BaseModel):
    problems: list[Problem]
    count: int


class ChatMessage(BaseModel):
    role: Literal["student", "tutor"]
    content: str = Field(strict=True, max_length=2 * MAX_STUDENT_CHARS)

    @field_validator("content")
    @classmethod
    def nonblank(cls, content: str) -> str:
        if not content.strip():
            raise ValueError("Message must not be blank")
        return content


class ChatRequest(BaseModel):
    problem_id: str = Field(strict=True, min_length=1, max_length=32, pattern=r"^[a-zA-Z0-9_-]+$")
    messages: list[ChatMessage] = Field(min_length=1, max_length=64)
    hints_used: int = Field(default=0, strict=True, ge=0, le=MAX_HINTS)
    hint_requested: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def validate_current_turn(self) -> "ChatRequest":
        if not self.hint_requested and self.messages[-1].role != "student":
            raise ValueError("A chat turn must end with a student message unless requesting a hint")
        return self


class ChatResponse(BaseModel):
    reply: str
    is_correct: bool = False
    progress: float = Field(ge=0, le=1)
    hints_used: int = Field(ge=0, le=MAX_HINTS)
    source: Literal["model", "template"]
    flags: list[str] = Field(default_factory=list)
    attempt_status: Literal["correct", "incorrect", "intermediate", "clarify", "none"] = "none"
    solution_ticket: str | None = None


class SolutionRequest(BaseModel):
    ticket: str = Field(strict=True, min_length=1, max_length=80)


class SolutionResponse(BaseModel):
    answer: str
    steps: list[str]
