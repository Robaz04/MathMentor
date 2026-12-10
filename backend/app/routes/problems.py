"""Problem bank endpoints"""
import json
import logging
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from ..models import Problem, ProblemsResponse, ProblemDetail
from ..config import PROBLEM_BANK_PATH

logger = logging.getLogger(__name__)
router = APIRouter()

# Load problem bank at startup
_problem_bank: list[ProblemDetail] = []


def load_problem_bank():
    """Load problems from JSON file"""
    global _problem_bank
    try:
        with open(PROBLEM_BANK_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
            _problem_bank = [ProblemDetail(**problem) for problem in data]
        logger.info(f"Loaded {len(_problem_bank)} problems from problem bank")
    except Exception as e:
        logger.error(f"Failed to load problem bank: {str(e)}")
        _problem_bank = []


@router.get("/problems", response_model=ProblemsResponse)
async def get_problems(
    difficulty: Optional[str] = Query(None, description="Filter by difficulty: Easy, Medium, or Hard")
):
    """Get list of problems without answers or solutions"""
    
    if not _problem_bank:
        raise HTTPException(status_code=503, detail="Problem bank not loaded")
    
    # Filter by difficulty if specified
    filtered = _problem_bank
    if difficulty:
        difficulty_normalized = difficulty.capitalize()
        filtered = [p for p in _problem_bank if p.difficulty == difficulty_normalized]
    
    # Convert to Problem model (without answer/solution)
    problems = [
        Problem(
            id=p.id,
            qid=p.qid,
            problem=p.problem,
            difficulty=p.difficulty,
            topic_name=p.topic_name,
            n_steps=p.n_steps
        )
        for p in filtered
    ]
    
    return ProblemsResponse(problems=problems, count=len(problems))


@router.get("/problems/{problem_id}")
async def get_problem_detail(problem_id: str):
    """Get single problem detail without answer or solution"""
    
    if not _problem_bank:
        raise HTTPException(status_code=503, detail="Problem bank not loaded")
    
    # Find problem
    problem = next((p for p in _problem_bank if p.id == problem_id), None)
    
    if not problem:
        raise HTTPException(status_code=404, detail=f"Problem {problem_id} not found")
    
    # Return without answer/solution
    return Problem(
        id=problem.id,
        qid=problem.qid,
        problem=problem.problem,
        difficulty=problem.difficulty,
        topic_name=problem.topic_name,
        n_steps=problem.n_steps
    )


def get_problem_with_solution(problem_id: str) -> Optional[ProblemDetail]:
    """Internal function to get problem with solution (for backend use only)"""
    return next((p for p in _problem_bank if p.id == problem_id), None)
