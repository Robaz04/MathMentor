"""Problem bank endpoints."""
import json
import logging

from fastapi import APIRouter, HTTPException, Response

from ..config import PROBLEM_BANK_PATH
from ..models import Problem, ProblemDetail, ProblemsResponse, SolutionRequest, SolutionResponse
from ..solution_ticket import valid_solution_ticket

logger = logging.getLogger(__name__)
router = APIRouter()

_problem_bank: list[ProblemDetail] | None = None


def load_problem_bank():
    global _problem_bank
    try:
        with open(PROBLEM_BANK_PATH, encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise ValueError("Expected a list of problem objects")
        _problem_bank = [ProblemDetail.model_validate(item) for item in data]
        logger.info("Loaded %d problems", len(_problem_bank))
    except (OSError, ValueError):
        logger.error("Could not load problem bank: %s", PROBLEM_BANK_PATH)
        _problem_bank = None


def problem_count() -> int:
    return len(_problem_bank or [])


def _public(problem: ProblemDetail) -> Problem:
    return Problem(**problem.model_dump(include=set(Problem.model_fields)))


@router.get("/problems", response_model=ProblemsResponse)
async def get_problems(topic: str | None = None, difficulty: str | None = None):
    if _problem_bank is None:
        raise HTTPException(status_code=503, detail="Problem bank not loaded")
    problems = [
        _public(problem) for problem in _problem_bank
        if (not topic or problem.topic == topic.strip().lower())
        and (not difficulty or problem.difficulty == difficulty.strip().capitalize())
    ]
    return ProblemsResponse(problems=problems, count=len(problems))


@router.get("/problems/{problem_id}", response_model=Problem)
async def get_problem_detail(problem_id: str):
    return _public(get_problem_with_solution(problem_id))


@router.post("/problems/{problem_id}/solution", response_model=SolutionResponse)
async def view_solution(problem_id: str, body: SolutionRequest, response: Response):
    if not valid_solution_ticket(problem_id, body.ticket):
        raise HTTPException(status_code=403, detail="Solution access is invalid or expired. Submit another answer first.")
    problem = get_problem_with_solution(problem_id)
    response.headers["Cache-Control"] = "no-store"
    return SolutionResponse(answer=problem.answer, steps=problem.solution)


def get_problem_with_solution(problem_id: str) -> ProblemDetail:
    if _problem_bank is None:
        raise HTTPException(status_code=503, detail="Problem bank not loaded")
    problem = next((p for p in _problem_bank if p.id == problem_id), None)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    return problem
