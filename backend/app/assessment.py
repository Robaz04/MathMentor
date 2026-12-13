"""Conservative assessment of explicit numeric attempts, independent of inference."""
import ast
import operator
import re
import unicodedata
from fractions import Fraction
from typing import Literal

from .models import MAX_STUDENT_CHARS, ProblemDetail

AttemptStatus = Literal["correct", "incorrect", "intermediate", "clarify", "none"]
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_LABEL = (
    r"(?:i (?:(?:think |believe |guess )?(?:my |the )?(?:final )?answer is |"
    r"(?:think |believe |guess )?it(?:'s| is) |(?:got|get|have|think) )|"
    r"(?:my |the )?(?:final )?(?:answer|result|total) (?:is|=)\s*|it(?:'s| is) )"
)
_VALUE = rf"(?P<currency>[$£€])?\s*(?P<value>\+?{NUMBER})(?:\s+(?P<units>[a-z]+(?: [a-z]+)?))?"
_CLAIM = re.compile(rf"(?P<label>{_LABEL})?\s*(?:(?P<expression>[\d,.+*/×÷x()\s-]+)\s*=\s*)?{_VALUE}[.!]?")
_AMBIGUOUS = re.compile(r"\b(?:not|never|no|or|maybe|perhaps|either|example|if|hint|guessing|approximately|around)\b|n't\b|[\"“”‘]|(?<![a-z])'|'(?![a-z])")
_LABEL_START = re.compile(_LABEL)
_FINAL_LABEL = re.compile(r"\b(?:answer|result|total)\b")
_EARLIER_CLAIM = re.compile(rf"(?<![a-z]){_LABEL}\s*[$£€]?\s*\+?{NUMBER}")
_FINAL_UNITS = {"p012": {"month", "months"}, "p027": {"dollar", "dollars"}, "p028": {"cookie", "cookies"}}
_ANTONIO = re.compile(r"^antonio (?:is|would be)\s+")
_AGE = re.compile(rf"(?P<years>{NUMBER})(?P<half> and a half)? years?(?: and (?P<months>{NUMBER}) months?)?(?: old)?")
_ISABELLA_AGE = re.compile(r"^(?:now )?isabella is (?:now )?")
_OPERATIONS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_UNITS = set("dollar dollars cent cents meters meter hours hour minutes minute seconds second items units percent".split())

# ponytail: bank-checked language for two replay problems; expand only with vetted step labels.
_STEPS = {
    "p027": ((r"jethro has", "20"), (r"twice (?:what )?jethro has is", "40"), (r"carmen has", "33")),
    "p028": ((r"matt (?:has|made|makes|baked)", "120"), (r"(?:matt|he) (?:made|makes|baked)", "10")),
}
_START_QUERY = re.compile(r"\b(?:how many cookies (?:did|does) matt (?:make|bake)|cookies (?:before|at first)|started with)\b")
_EQUATION = re.compile(
    rf"(?<![\w.,=+*/×÷$£€^%-])(?P<left>[\d(+\-][\d,.+*/×÷x()\s-]*?)\s*=\s*"
    rf"(?P<right>[+-]?{NUMBER})(?![.,]?\d|\s*(?:[=+*/×÷^:%-]|x\s*[\d(]))"
)
_CLAUSES = re.compile(r"[;!?]\s*|\.(?!\d)\s*|,\s+(?=[a-z])|\s+and\s+(?=matt\b|jim\b|jethro\b|carmen\b)")
# ponytail: match only bank-vetted claims and exact operations; no prose inference.
_COOKIE_STEPS = (
    (r"(?:matt|he) (?:used|uses|has) 20 pounds(?: of flour)?|20 pounds of flour", "(?:4\\*5|5\\*4)", "20",
     "Your total flour checks out. Divide it by the flour needed for each batch."),
    (r"(?:matt|he) (?:made|makes|baked) 10 batches|10 batches", "20/2", "10",
     "Your batch count checks out. Use the number of cookies in each batch to find how many Matt made."),
    (r"matt (?:has|had|made|makes|baked) 120(?: cookies(?: in total)?)?", "(?:10\\*12|12\\*10)", "120",
     "You found how many cookies Matt made. Subtract what Jim ate from that starting amount."),
)


def normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).translate(str.maketrans("’−", "'-")).casefold().strip()


def _quantity(raw: str) -> Fraction:
    return Fraction(raw.replace(",", ""))


def _age_in_months(text: str) -> Fraction | None:
    age = _AGE.fullmatch(text.rstrip(".!?"))
    if not age or (age["half"] and age["months"]):
        return None
    return 12 * _quantity(age["years"]) + (6 if age["half"] else _quantity(age["months"] or "0"))


def _expression(raw: str) -> Fraction:
    # Restricted AST, exact decimal arithmetic; never execute student text.
    tokens = re.findall(rf"{NUMBER}|[.+*/×÷x()-]|\S", raw)
    if len(tokens) > 31 or any(not re.fullmatch(rf"{NUMBER}|[+*/×÷x()-]", token) for token in tokens):
        raise ValueError
    source = " ".join(tokens).replace("×", "*").replace("x", "*").replace("÷", "/").replace(",", "")

    def visit(node: ast.expr) -> Fraction:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Fraction(ast.get_source_segment(source, node))
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATIONS:
            return _OPERATIONS[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError

    return visit(ast.parse(source, mode="eval").body)


def reasoning_notes(text: str, problem: ProblemDetail) -> str:
    """Return fixed, public-safe feedback for recognized reasoning, not a grade."""
    if len(text) > MAX_STUDENT_CHARS:
        return ""
    text = " ".join(normalize(text).split())
    if len(text) > MAX_STUDENT_CHARS or _AMBIGUOUS.search(text):
        return ""

    equations = set()
    for equation in _EQUATION.finditer(text):
        if text[:equation.start()].rstrip().endswith(tuple("=+*/×÷^:%-$£€")):
            continue
        left, right = equation.groups()
        if left.startswith("(") and left.count("(") == left.count(")") + 1 and text[equation.end():].lstrip().startswith(")"):
            left = left[1:].lstrip()
        try:
            value = _quantity(right)
            if _expression(left) != value:
                return "Your equation does not balance. Recalculate the left side before trusting the result."
        except (SyntaxError, ValueError, ZeroDivisionError):
            continue
        equations.add((re.sub(r"\s+", "", left).replace("×", "*").replace("x", "*").replace("÷", "/"), value))

    clauses = [re.sub(r"^(?:(?:and|because|so)\s+)+", "", part.strip()) for part in _CLAUSES.split(text)]
    if problem.id == "p001" and "13" in problem.step_results and (
        ("5+8", Fraction(13)) in equations or re.search(r"\bfive plus eight is thirteen\b", text)
    ):
        return "The first two distances add up correctly. Compare their combined distance with the total distance."
    if problem.id == "p027" and {"20", "40", "33"} <= set(problem.step_results):
        if (re.search(r"\b(?:60|sixty) dollars\b.*\bdivided by (?:three|3) and got (?:twenty|20)\b", text)
                and re.search(r"\badded (?:seven|7)\b", text)):
            return "Your division for Jethro checks out. For Carmen, being short means subtracting from twice Jethro's amount, not adding."
        money = rf"\$?({NUMBER})(?![.,]?\d)(?=\s+dollars?\b|$)"
        jethro = [match[1] for part in clauses if (match := re.match(rf"jethro has {money}", part))]
        carmen = [match[1] for part in clauses if (match := re.match(rf"carmen (?:needs )?has {money}", part))]
        jethro_ok = all(_quantity(amount) == 20 for amount in jethro) and (bool(jethro) or ("60/3", 20) in equations)
        if any(_quantity(amount) != 33 for amount in carmen):
            note = "Jethro's amount checks out, but Carmen's needs another look. " if jethro_ok else "Recheck Carmen's amount. "
            return note + "Double Jethro's amount first, then subtract how much Carmen is short."
        if carmen or ("40-7", 33) in equations:
            return "Carmen's amount checks out. Combine it with Patricia's and Jethro's amounts."
        if {("20*2", 40), ("2*20", 40)} & equations:
            return "You correctly doubled Jethro's amount. Subtract how much Carmen is short."
        if jethro_ok:
            return "Jethro's amount checks out. Double it before working out Carmen's amount."
    if problem.id == "p028":
        for claim, operation, value, note in reversed(_COOKIE_STEPS):
            if value in problem.step_results and (any(re.fullmatch(claim, part) for part in clauses) or any(
                re.fullmatch(operation, left) and result == Fraction(value) for left, result in equations
            )):
                return note
        if "120" in problem.step_results and any(re.fullmatch(r"jim (?:eats|ate) 15 cookies?", part) for part in clauses):
            return "You identified how many cookies Jim ate. That amount comes out of Matt's starting count."
    return ""


def assess(text: str, problem: ProblemDetail, previous_question: str) -> AttemptStatus:
    text = " ".join(normalize(text).split())
    if not re.search(r"\d", text):
        return "none"
    if _AMBIGUOUS.search(text):
        return "clarify"

    for label, expected in _STEPS.get(problem.id, ()):
        step = re.fullmatch(rf"{label} \s*{_VALUE}(?:[.!]|[.!]? (?:is (?:it|that) (?:right|correct)\?|right\?))?", text)
        allowed = {"cookies", "cookie", None} if problem.id == "p028" and expected == "120" else (
            {"batches", "batch"} if problem.id == "p028" else {"dollars", "dollar", None}
        )
        if (step and step["units"] in allowed and step["currency"] in ({None, "$"} if problem.id == "p027" else {None})
                and _quantity(step["value"]) == Fraction(expected) and expected in problem.step_results):
            return "intermediate"

    # A conclusion inside prose must be explicit and at the end. Do not grade trailing incidental numbers.
    tail = re.split(r"[!?]\s+|\.(?!\d)\s+|(?:[,;]\s*|\s+)(?=so\b|therefore\b|thus\b)", text)[-1]
    tail = re.sub(r"^(?:so|therefore|thus)\b[, ]+", "", tail)
    antonio = problem.id == "p012" and bool(_ANTONIO.match(tail))
    claim = _ANTONIO.sub("", tail) if antonio else tail
    if problem.id == "p012":
        prefix = text[:text.rfind(tail)]
        if re.search(r"\bantonio (?:is|would be)\s+\d", prefix):
            return "clarify"
        following_isabella = "isabella" in normalize(previous_question) and "antonio" not in normalize(previous_question)
        age = _age_in_months(claim)
        isabella = _age_in_months(_ISABELLA_AGE.sub("", text)) if _ISABELLA_AGE.match(text) else None
        if isabella is not None or (not antonio and following_isabella and age is not None):
            value = isabella if isabella is not None else age
            return "intermediate" if value in map(Fraction, problem.step_results) else "clarify"
        if age is not None and (antonio or tail == text):
            if "=" in prefix or _EARLIER_CLAIM.search(prefix):
                return "clarify"
            return "correct" if age == Fraction(problem.answer) else "incorrect"
        claim = re.sub(r"\b(months?)\s+old(?=[.!?]?$)", r"\1", claim).rstrip("?")
    match = _CLAIM.fullmatch(claim)
    if not match:
        return "clarify" if "=" in text or _CLAIM.match(text) or _LABEL_START.match(tail) or re.match(r"[-+]\s*\d", tail) else "none"
    label, expression, currency, value, units = match.groups()
    explicit = antonio or bool(label and _FINAL_LABEL.search(label))
    prefix = text[:text.rfind(tail)]
    if tail != text and (not explicit or "=" in prefix or _EARLIER_CLAIM.search(prefix)):
        return "clarify"
    unit = re.sub(r" (?:left|remaining)$", "", units or "")
    if currency and (problem.id in {"p012", "p028"} or (problem.id == "p027" and currency != "$")):
        return "clarify"
    if unit:
        allowed = _FINAL_UNITS.get(problem.id)
        if allowed is None:
            allowed = _UNITS | set(re.findall(rf"{NUMBER}\s+([a-z]+)", normalize(problem.problem)))
        if unit not in allowed:
            return "clarify"
    candidate = _quantity(value)
    if expression:
        try:
            if _expression(expression) != candidate:
                return "clarify"
        except (SyntaxError, ValueError, ZeroDivisionError):
            return "clarify"
    answer = Fraction(str(problem.answer_value))
    if not explicit:
        if (problem.id == "p028" and not expression and (not units or units == unit)
                and _START_QUERY.search(normalize(previous_question))):
            return "intermediate" if candidate == 120 else "clarify"
        if candidate != answer and candidate in map(Fraction, problem.step_results):
            return "clarify"
    return "correct" if candidate == answer else "incorrect"
