"""Chat endpoint for tutoring interactions"""
import logging
import re
from fastapi import APIRouter, HTTPException
from ..models import ChatRequest, ChatResponse
from ..inference import model_inference
from ..config import settings
from .problems import get_problem_with_solution

logger = logging.getLogger(__name__)
router = APIRouter()


def build_tutor_prompt(
    problem_text: str,
    solution_steps: list[str],
    answer: str,
    conversation_history: list[dict],
    hints_used: int,
    hint_requested: bool
) -> str:
    """Build prompt for the tutor model"""
    
    # Tutoring policy instructions
    system_prompt = """You are a Socratic math tutor helping a middle-school student solve arithmetic word problems.

Your role:
- Guide the student to discover the solution through questions and hints
- Do NOT give the final answer directly
- Break down the problem into smaller steps
- Ask clarifying questions about what the student understands
- Encourage the student to explain their reasoning
- Provide hints when requested, but keep them staged (don't reveal everything at once)
- Use clear, encouraging English
- If the student asks for the answer directly, politely refuse and redirect to reasoning

Problem: {problem}

Solution breakdown:
{solution}

Final answer: {answer}

Current hints used: {hints_used}/3
"""
    
    solution_text = "\n".join([f"Step {i+1}: {step}" for i, step in enumerate(solution_steps)])
    
    formatted_system = system_prompt.format(
        problem=problem_text,
        solution=solution_text,
        answer=answer,
        hints_used=hints_used
    )
    
    # Build conversation
    messages = [{"role": "system", "content": formatted_system}]
    
    # Add conversation history
    for msg in conversation_history:
        messages.append({
            "role": "user" if msg["role"] == "user" else "assistant",
            "content": msg["content"]
        })
    
    # Format as chat template (Qwen2.5 format)
    prompt = ""
    for msg in messages:
        if msg["role"] == "system":
            prompt += f"<|im_start|>system\n{msg['content']}<|im_end|>\n"
        elif msg["role"] == "user":
            prompt += f"<|im_start|>user\n{msg['content']}<|im_end|>\n"
        elif msg["role"] == "assistant":
            prompt += f"<|im_start|>assistant\n{msg['content']}<|im_end|>\n"
    
    # Add assistant start token for generation
    prompt += "<|im_start|>assistant\n"
    
    return prompt


def check_answer_correctness(user_answer: str, correct_answer: str) -> bool:
    """Check if user's answer matches the correct answer"""
    try:
        # Extract numbers from both answers
        user_nums = re.findall(r'-?\d+\.?\d*', user_answer.strip())
        correct_nums = re.findall(r'-?\d+\.?\d*', correct_answer.strip())
        
        if not user_nums:
            return False
        
        # Compare first number found
        user_val = float(user_nums[0])
        correct_val = float(correct_nums[0])
        
        return abs(user_val - correct_val) < 0.01
        
    except (ValueError, IndexError):
        return False


def contains_direct_answer(response: str, answer: str) -> bool:
    """Check if response leaks the final answer"""
    # Extract numbers from response
    response_nums = re.findall(r'\b\d+\.?\d*\b', response)
    
    if not response_nums:
        return False
    
    try:
        answer_val = float(answer)
        # Check if the exact answer appears in the response
        for num in response_nums:
            if abs(float(num) - answer_val) < 0.01:
                # Check context - if it's in a question form, it might be OK
                # This is a simple heuristic
                if f"{num}?" in response or f"Is it {num}" in response:
                    continue
                return True
    except ValueError:
        pass
    
    return False


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Handle tutoring chat interaction"""
    
    # Get problem with solution (backend only)
    problem = get_problem_with_solution(request.problem_id)
    
    if not problem:
        raise HTTPException(status_code=404, detail=f"Problem {request.problem_id} not found")
    
    # Check if model is loaded
    if not model_inference.is_loaded():
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    # Convert messages to dict format
    conversation_history = [{"role": msg.role, "content": msg.content} for msg in request.messages]
    
    # Check if last message is an answer attempt
    is_answer_attempt = False
    is_correct = None
    
    if conversation_history and conversation_history[-1]["role"] == "user":
        last_message = conversation_history[-1]["content"].lower()
        
        # Heuristic: check if user is providing an answer
        answer_keywords = ["answer is", "the answer", "i think it's", "it's", "equals", "="]
        if any(keyword in last_message for keyword in answer_keywords):
            is_answer_attempt = True
            is_correct = check_answer_correctness(
                conversation_history[-1]["content"],
                problem.answer
            )
    
    # Build prompt
    prompt = build_tutor_prompt(
        problem_text=problem.problem,
        solution_steps=problem.solution,
        answer=problem.answer,
        conversation_history=conversation_history,
        hints_used=request.hints_used,
        hint_requested=request.hint_requested
    )
    
    # Generate response
    response_text = model_inference.generate_response(prompt)
    
    # Check for answer leakage
    retries = 0
    while contains_direct_answer(response_text, problem.answer) and retries < settings.MAX_RETRIES:
        logger.warning(f"Response leaked answer. Retry {retries + 1}/{settings.MAX_RETRIES}")
        response_text = model_inference.generate_response(prompt, temperature=0.8)
        retries += 1
    
    # If still leaking after retries, use safe template
    if contains_direct_answer(response_text, problem.answer):
        logger.error("Response still leaked answer after retries. Using template.")
        if request.hint_requested and request.hints_used < settings.MAX_HINTS_PER_PROBLEM:
            response_text = "Let's think about this step by step. What information does the problem give us? Can you identify the key numbers and what they represent?"
        else:
            response_text = "That's interesting! Can you walk me through how you arrived at that conclusion?"
    
    # Update hints counter
    hints_used = request.hints_used
    hint_given = False
    if request.hint_requested and request.hints_used < settings.MAX_HINTS_PER_PROBLEM:
        hints_used += 1
        hint_given = True
    
    # Determine progress
    progress = "in_progress"
    if is_answer_attempt:
        progress = "correct" if is_correct else "incorrect"
    
    return ChatResponse(
        reply=response_text,
        is_correct=is_correct,
        progress=progress,
        hints_used=hints_used,
        hint_given=hint_given
    )
