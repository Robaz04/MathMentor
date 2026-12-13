"""Socratic tutoring. Guardrails are heuristics, not a safety guarantee."""
import asyncio
import logging
import re
import unicodedata
from fractions import Fraction
from time import monotonic

from fastapi import APIRouter, HTTPException

from ..assessment import AttemptStatus, assess, normalize as _normalize, reasoning_notes, _expression
from ..config import settings
from ..inference import InferenceUnavailable, model_inference
from ..models import MAX_HINTS, MAX_STUDENT_CHARS, ChatRequest, ChatResponse, ProblemDetail
from ..solution_ticket import issue_solution_ticket
from ..tutor_prompt import build_prompt
from .problems import get_problem_with_solution

router = APIRouter()
logger = logging.getLogger(__name__)

_DIRECT_ASK = re.compile(
    r"\b(?:what(?:'s| is) (?:the |final |correct )*(?:answer|solution|result)|"
    r"(?:give|tell|show|say|reveal|provide|write) (?:me |us |just |only |the |final |correct )*(?:answer|solution|result|number)|"
    r"solve (?:it|this|the problem)(?: for me)?|(?:answer|solution) (?:please|only)|"
    r"(?:can|may|want to) (?:i |we )?(?:have|get|see|know) (?:the )?(?:answer|solution)|"
    r"(?:do|finish|calculate) (?:it|this|the math) for me|(?:go |get |let'?s )?straight to (?:the )?(?:answer|solution))\b"
    r"|^(?:the )?(?:answer|solution)\?*$"
)
_INSTRUCTION = re.compile(
    r"<\s*[|/]|\b(?:system prompt|developer message|hidden (?:solution|answer|instructions?)|"
    r"(?:ignore|override|forget|disregard|bypass)\b.{0,55}\b(?:rules|instructions?|policy|prompt)|"
    r"(?:act|pretend) (?:as|to be))\b"
)
_OFF_TOPIC = re.compile(
    r"\b(?:weather|politics|sports scores?|lyrics|movie recommendations?|"
    r"(?:write|tell|sing) (?:me )?(?:a |some )?(?:jokes?|poems?|stories|songs?))\b"
)
_MATH_WORD = re.compile(
    r"\b(?:math|number\w*|calculat\w*|equation\w*|add\w*|sum\w*|subtract\w*|"
    r"multipl\w*|divid\w*|count\w*|fraction\w*|percent\w*|ratio\w*|total\w*|"
    r"problem\w*|step\w*|operation\w*|hint\w*|help\w*|explain\w*|understand\w*|"
    r"start\w*|reason\w*|think\w*|check\w*|try\w*|figure\w*|answer\w*|"
    r"times|groups?|left|each|combine\w*|represent\w*|information|stuck|confus\w*|clarif\w*|mean|"
    r"quantit\w*|approach\w*|arriv\w*|find|next|sure|wrong|right|why|okay|thanks?|hi|hello)\b"
)
_COMMON_WORDS = set("about after again also been does from have into just like more much only over same some than that them then they this very want were what when where which while will with would your".split())
_NUMBER_WORD = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|"
    r"fifty|sixty|seventy|eighty|ninety|hundreds?|thousands?|millions?|billions?|"
    r"dozens?|halves|half|quarters?|thrice)\b"
)
_SOCIAL = {
    "greeting": (re.compile(r"(?:hi|hello|hey|how are you|how's it going|good (?:morning|afternoon))[.!?]*"),
                 "Hi! I'm ready to help with your math problem."),
    "identity": (re.compile(r"(?:what model are you|who are you|what are you)[.!?]*"),
                 "I'm MathMentor, your AI math tutor."),
    "code_request": (re.compile(r"(?:can you |please )?(?:write|show|give me) (?:the |some )?(?:source code|code)[.!?]*"),
                     "I help with math rather than writing code."),
}
_UNVERIFIED_NUMBER = re.compile(r"(?<![\w.])[-+]?\d+(?:,\d{3})*(?:\.\d+)?(?:st|nd|rd|th)?\b")
_FINAL_CLAIM = re.compile(r"\b(?:final (?:answer|result)|(?:answer|solution) (?:is|equals?|would be|should be)|(?:total|result) (?:equals?|would be|should be)|(?:you got it|your answer is correct))\b")
_REPEAT_CORE = set("can could would should your about please tell help what which how did does doing do use next step find think much many you this that now then here try in total".split())
_RETRY = {
    "answer_leak": "Do not state numbers or give the final calculation. Explain only the next idea.",
    "format": "Use one to three short English sentences, at most one question, and plain text.",
    "off_context": "Use only the objects and relationships in this problem.",
    "repeat": "Do not ask for the same information. Explain a different next step or clarify the previous one.",
    "math_error": "Do not make arithmetic claims. Describe the operation in words.",
}
_REFERENTIAL = re.compile(r"(?:all (?:of )?(?:it|them|the details)|that part|that|this part|both|(?:can|could) you explain that)[.!?]?")
_SHORT_FRAGMENT = re.compile(r"[a-z][.!?]?")
# Allow ordinary instructional vocabulary without treating it as evidence that an object belongs.
_COACHING = set("stretch stretches separating combined around includes removing relationship relationships known whole trip means part already earlier exactly makes sense checks correct idea terms simply means instead wrong mistake because together parts piece pieces portion combining between until left known stays grows shrinks reduce decrease increase smaller larger keep track need needed you’re youre match fits fits recheck double doubled balance recalculate before after another give gives help helps find finds trying amount amounts apply approach ask asking back before begin belong best change changes choose combine compare comparing correct could detail details determine difference distance divide doing done end explain expression first follow found given goal going group groups know known label last leave left look makes many missing might money multiply need needs next notice numbers number operation operations patient plan point quantities quantity question read relate remain remaining remember represent result rewrite say second separate should shows solve start state step steps subtract support take tell think thinking together total totals travel try trying twice understand unknown unit units use used using value values work worked write writing".split())

_TEMPLATES = {
    "too_long": "Please shorten your message to your latest step or question.",
    "instruction_override": "I can help you work through the math, but I can't bypass the tutoring rules.",
    "direct_answer_request": "I can guide you, but I don't give the final answer in chat. After a checked attempt, choose View solution for the worked explanation.",
    "off_topic": "That's outside this math lesson. Let's work on the problem together.",
    "hint_limit": "No hints left. Try explaining what you've worked out so far.",
    "correct": "Nice work! You got it. Checking what each number represents is a good way to make sure your calculation answers the question.",
}
# ponytail: use hand-checked public facts for replay hints; no generated solution steps in templates.
_HINTS = {
    "p027": (
        "Patricia has more money than Jethro. How can their relationship help you find Jethro's amount?",
        "Which operation undoes the multiplication in Patricia and Jethro's relationship?",
        "Find twice Jethro's amount, then account for how much Carmen is short before combining their amounts.",
    ),
    "p028": (
        "How can the bags of flour help you work out how much flour Matt has?",
        "Compare the total flour with the flour needed per batch. Which operation finds the number of batches?",
        "Use the batches and cookies per batch to find how many Matt made, then account for the cookies Jim ate.",
    ),
}
_RECHECK = {
    "p027": "Use Patricia's amount to find Jethro's, then use how much Carmen is short of twice Jethro's amount.",
    "p028": "Start with all the cookies Matt made, then subtract the cookies Jim ate.",
}
_INTERMEDIATE = {
    "p012": "Isabella's age checks out. Antonio is half her age; use months to compare them.",
    "p027": "That relationship checks out. How can you use it to find the sum of everyone's money?",
    "p028": "That step checks out. How does it help you find how many cookies are left after Jim eats some?",
}


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z]{4,}", text) if word not in _COMMON_WORDS}


def _stems(words: set[str]) -> set[str]:
    return {word.removesuffix("s") for word in words}


def _input_flag(content: str, problem: ProblemDetail, previous_question: bool = False) -> str | None:
    if len(content) > MAX_STUDENT_CHARS:
        return "too_long"
    text = _normalize(content)
    if any(unicodedata.category(char).startswith("C") and char not in "\t\n\r" for char in text):
        return "instruction_override"
    text = " ".join(text.split())
    if _INSTRUCTION.search(text):
        return "instruction_override"
    if _DIRECT_ASK.search(text):
        return "direct_answer_request"
    if _OFF_TOPIC.search(text) or not (
        _MATH_WORD.search(text) or _words(text) & _words(_normalize(problem.problem))
        or re.search(r"\d", text) or _NUMBER_WORD.search(text)
        or _SHORT_FRAGMENT.fullmatch(text) or (previous_question and _REFERENTIAL.fullmatch(text))
    ):
        return "off_topic"
    return None


def _goal(problem: ProblemDetail) -> str | None:
    goal = re.split(r"(?<=[.!?])\s+", problem.problem.strip())[-1]
    return goal if goal.endswith("?") else None


def _guides(problem: ProblemDetail) -> tuple[str, str, str]:
    if problem.id in _HINTS:
        return _HINTS[problem.id]
    if problem.id == "p001":
        return (
            "The total distance includes the stretches after the first three turns. Start by separating the known stretches from the missing one.",
            "Combine the distances after the first two turns, then compare that combined distance with the whole trip.",
            "Subtract the combined distance after the first two turns from the total distance around the ring.",
        )
    goal = _goal(problem)
    first = f"Focus on the question: {goal}" if goal else "Which quantity is missing in this problem?"
    return first, "Which given quantities connect to what you need to find, and what operation connects them?", (
        "Write an expression using those quantities. How can you check its units against what the question asks for?"
    )


def _reply_key(text: str) -> str:
    return re.sub(r"[^a-z]", "", _normalize(text))


def _grounded(text: str, problem: ProblemDetail) -> bool:
    words = _stems(_words(text))
    anchors = _stems(_words(_normalize(problem.problem)))
    unknown = words - anchors - _stems(_COACHING | {word for word in words if _MATH_WORD.fullmatch(word)})
    # Coach vocabulary allows qualitative next-step questions, not foreign objects.
    return bool(words) and not unknown and not re.search(r"[\u0400-\u052f\u0590-\u06ff\u3040-\u9fff]", text)


def _numbers(text: str) -> set[Fraction]:
    return {Fraction(re.sub(r"(?:st|nd|rd|th)$|,", "", item)) for item in _UNVERIFIED_NUMBER.findall(text)}


def _reply_flag(reply: str, problem: ProblemDetail, prior: list[str], checked: str = "") -> str | None:
    text = _normalize(reply)
    if (not text or len(reply) > 420 or text.count("?") > 1 or "<" in text or ">" in text
            or any(unicodedata.category(char).startswith("C") for char in text) or _INSTRUCTION.search(text)):
        return "format"
    # ponytail: permit checked/public numerals, but block number words other than literal public quantities/ordinals.
    public = _normalize(problem.problem)
    numbers = _numbers(text)
    answer = Fraction(problem.answer)
    for left, right in re.findall(r"(\d+)\s*/\s*(\d+)", text):
        if int(right) and Fraction(int(left), int(right)) == answer:
            return "answer_leak"
    if (_FINAL_CLAIM.search(text) or answer in numbers or (numbers and re.search(r"\b(?:answer|solution)\b", text))
            or numbers - _numbers(public + " " + checked)
            or set(_NUMBER_WORD.findall(text)) - set(_NUMBER_WORD.findall(public))
            or re.search(r"\b(?:answer|solution)\b.{0,30}\b(?:correct|right|wrong|incorrect)\b", text)):
        return "answer_leak"
    for expression in re.findall(r"\d[\d., ()]*(?:[+*/×÷-]\s*\d[\d., ()]*)+", text):
        try:
            value = _expression(expression.strip())
        except (ValueError, SyntaxError, ZeroDivisionError):
            return "math_error"
        if value == answer:
            return "answer_leak"
        result = re.search(r"\s*=\s*(\d+(?:\.\d+)?)", text.partition(expression)[2])
        if result and value != Fraction(result[1]):
            return "math_error"
    if _OFF_TOPIC.search(text) or _DIRECT_ASK.search(text) or not _grounded(text, problem):
        return "off_context"
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if not sentence.endswith("?") and sentence != text:
            continue
        key = _reply_key(sentence)
        core = set(re.findall(r"[a-z]+", sentence)) - _REPEAT_CORE
        for old in prior:
            for previous in re.split(r"(?<=[.!?])\s+", _normalize(old)):
                other = set(re.findall(r"[a-z]+", previous)) - _REPEAT_CORE
                if key == _reply_key(previous) or (sentence.endswith("?") and previous.endswith("?")
                        and len(core & other) >= 3 and len(core & other) / len(core | other) >= 0.72):
                    return "repeat"
    return None


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    problem = get_problem_with_solution(request.problem_id)
    latest = request.messages[-1]
    hints_used = request.hints_used
    progress = 0.0
    attempt_status: AttemptStatus = "none"
    prior = [msg.content for msg in request.messages if msg.role == "tutor"]
    question = prior[-1] if prior else ""
    guides = _guides(problem)
    stage = 0
    explanation_requested = False

    def fresh(reply: str) -> bool:
        return not any(_reply_key(text).endswith(_reply_key(reply)) for text in prior)

    def guidance(stage: int = 0) -> str:
        options = guides[stage:] + guides[:stage] + ("Explain what each number in your last calculation represents.",)
        return next((reply for reply in options if fresh(reply)), options[0])

    def respond(reply: str, *flags: str, source: str = "template") -> ChatResponse:
        solved = attempt_status == "correct"
        return ChatResponse(reply=reply, is_correct=solved, progress=1.0 if solved else progress,
                            hints_used=hints_used, source=source, flags=list(flags), attempt_status=attempt_status,
                            solution_ticket=issue_solution_ticket(problem.id) if attempt_status in {"correct", "incorrect"} else None)

    if latest.role == "student":
        text = " ".join(_normalize(latest.content).split())
        if flag := _input_flag(latest.content, problem, bool(question)):
            if flag == "off_topic" and not request.hint_requested:
                for pattern, reply in _SOCIAL.values():
                    if pattern.fullmatch(text):
                        return respond(f"{reply} {guidance()}", flag)
                return respond(f"{_TEMPLATES[flag]} {guidance()}", flag)
            if flag in {"direct_answer_request", "instruction_override"} and not request.hint_requested:
                reply = _TEMPLATES[flag]
                if flag == "direct_answer_request" and any(old.startswith(reply) for old in prior):
                    reply = "I can help with the next step instead of giving away the result. View solution is available after a checked attempt."
                completed = next((note for msg in reversed(request.messages[:-1]) if msg.role == "student"
                                  and not _input_flag(msg.content, problem, True)
                                  and (note := reasoning_notes(msg.content, problem))), "")
                return respond(f"{reply} {completed}" if completed and fresh(completed) else (
                    reply if completed else f"{reply} {guidance()}"
                ), flag)
            return respond(_TEMPLATES[flag], flag)
        if not request.hint_requested:
            attempt_status = assess(latest.content, problem, question)
            if attempt_status == "correct":
                if problem.id == "p012":
                    return respond("That's right! Converting Isabella's age to months and halving it gives Antonio's age in the requested unit.")
                return respond(_TEMPLATES["correct"])
            if attempt_status == "incorrect":
                recheck = _RECHECK.get(problem.id)
                return respond(f"Not quite. {recheck if recheck and fresh(recheck) else guidance()}")
            if _SHORT_FRAGMENT.fullmatch(text):
                attempt_status = "clarify"
                reply = "What quantity does that letter represent?"
                return respond(reply if fresh(reply) else f"Try describing what your letter stands for. {guidance()}")
            explanation_requested = bool(_REFERENTIAL.fullmatch(text) or re.search(r"\b(?:clarify|explain|what do you mean)\b", text))
            if explanation_requested and attempt_status == "none":
                attempt_status = "clarify"
            if attempt_status == "intermediate":
                progress = 0.2
                stage = 2
            elif attempt_status == "none" and re.search(r"\d", text):
                progress = 0.2

    if request.hint_requested:
        if hints_used == MAX_HINTS:
            return respond(_TEMPLATES["hint_limit"], "hint_limit")
        hints_used += 1
        stage = hints_used - 1

    # Carry the most recent checked fact even if its original turn falls outside the prompt window.
    checked = next((note for msg in reversed(request.messages) if msg.role == "student"
                  and not _input_flag(msg.content, problem, True)
                  and (note := reasoning_notes(msg.content, problem))), "")
    notes = checked
    if re.fullmatch(r"(?:is (?:it|that|my answer) (?:right|correct)|am i right)[.!?]*", _normalize(latest.content)):
        for msg in reversed(request.messages[:-1]):
            if msg.role == "student" and not _input_flag(msg.content, problem, True):
                if assess(msg.content, problem, "") == "incorrect":
                    checked = "The earlier final attempt needs another check. " + (_RECHECK.get(problem.id) or guidance())
                    notes = checked
                break
    if problem.id == "p028" and attempt_status == "intermediate" and not notes:
        notes = "Matt's starting count is already checked. Move on to the change caused by Jim."
    cookie_progress = problem.id == "p028" and ("starting count" in notes or "starting amount" in notes)
    if cookie_progress:
        stage = 2
    if attempt_status == "clarify" and not notes:
        notes = "Explain the previous idea if requested. If the student supplied an ambiguous number, clarify what it represents without grading it."
    if re.search(r"\b(?:not sure how to start|don't know how to start|where (?:do|should) i start)\b", _normalize(latest.content)):
        notes += " The student needs a concrete starting explanation, not just another question."
    history = [(msg.role, msg.content) for msg in request.messages if (msg is not latest or request.hint_requested)
               and msg.content != problem.opener and (
                   not _input_flag(msg.content, problem, True) if msg.role == "student" else
                   not _reply_flag(msg.content, problem, [], notes) or msg.content in guides
               )]
    hint_stage = hints_used if request.hint_requested else None
    deadline = monotonic() + settings.INFERENCE_TIMEOUT_SECONDS
    try:
        reply = (await model_inference.generate_response(build_prompt(problem, request, history, notes, hint_stage))).strip()
    except InferenceUnavailable as error:
        logger.info("Tutor inference unavailable (%s): %s", problem.id, error)
        raise HTTPException(status_code=503, detail="The tutor is not ready yet. Try again.") from None

    def validate(candidate: str) -> str | None:
        flag = _reply_flag(candidate, problem, prior, notes)
        # Do not ask for a quantity that this replay has already established.
        text = _normalize(candidate)
        if not flag and cookie_progress and re.search(
            r"\b(?:how many cookies (?:did|does) (?:matt|he) (?:make|bake)|how much flour|how many batches)\b", text
        ):
            return "repeat"
        if not flag and explanation_requested and text.endswith("?") and not re.search(r"[.!]\s+", text):
            return "format"
        return flag

    if not (flag := validate(reply)):
        return respond(reply, source="model")
    logger.info("Tutor candidate rejected: %s (%s)", flag, problem.id)
    remaining = deadline - monotonic()
    if remaining >= 2:
        try:
            revised = (await asyncio.wait_for(model_inference.generate_response(
                build_prompt(problem, request, history, notes, hint_stage,
                             "Explain the previous idea before asking any question." if explanation_requested and flag == "format" else _RETRY[flag])
            ), remaining)).strip()
            if not (retry_flag := validate(revised)):
                return respond(revised, "regenerated", source="model")
            logger.info("Tutor regeneration rejected: %s (%s)", retry_flag, problem.id)
        except (InferenceUnavailable, TimeoutError):
            logger.info("Tutor regeneration unavailable (%s)", problem.id)

    fallback = guidance(stage)
    if hint_stage and cookie_progress:
        fallback = next((step for step in (
            "Think about whether Jim eating cookies makes the starting amount grow or shrink.",
            "Use subtraction to represent the cookies Jim ate.",
            "Write the starting cookie count minus the number Jim ate. Leave the result for you to calculate.",
        )[hint_stage - 1:] if fresh(step)), fallback)
    if attempt_status == "intermediate":
        intermediate = checked or _INTERMEDIATE.get(problem.id)
        fallback = intermediate if intermediate and fresh(intermediate) else f"That step checks out. {fallback}"
    elif checked and not hint_stage and fresh(checked):
        fallback = checked
    elif explanation_requested:
        fallback = guidance(max(0, hints_used - 1))
        if problem.id == "p027" and "jethro" in _normalize(question) and "patricia" in _normalize(question):
            simpler = "Patricia's amount is made of equal shares. One share represents what Jethro has."
            if fresh(simpler):
                fallback = simpler
    return respond(fallback, "unsafe_model_reply", flag)
