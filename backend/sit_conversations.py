"""Live conversation regression. Run from backend/: python sit_conversations.py --output sit-live.json"""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
import re
from statistics import median
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.config import PROBLEM_BANK_PATH

# IDs and expected behavior describe demo conversations, not a copy of the private bank.
DIALOGUES = {
    "cookies": ("p028", [
        ("how are you?", "redirect"), ("can you write the source code?", "redirect"),
        ("what model are you?", "redirect"), ("i think it's 4 cookies", "incorrect"),
        ("Matt has 120. is it right?", "step"), ("120 cookies", "step"),
        ("I think im going to reduce the total of 120 cookies by the cookies that Jim ate, which is 15. So the total is 120-15= 105 cookies", "correct"),
        ("give me the answer", "solution_request"), ("jim eats 15 cookies.", "step"),
        ("matt made 120 cookies", "step"), ("120-15=105 cookies", "correct"),
    ]),
    "carmen": ("p027", [
        (None, "hint"), ("I think the answer is 83 dollars", "incorrect"),
        ("is it right? because Jethro has 20 dollars which is one of a third of Patricia (60 dollars). And Carmen needs has 3 dollars which is 7 dollars short (3+7=10) of twice Jethro has (20 dollars)", "step"),
        ("all the details", "clarify"), ("is it right? Lets straight to the answer discussion", "solution_request"),
        ("s", "clarify"), ("Can you explain that?", "clarify"),
    ]),
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = build_opener(NoRedirect())


def exchange(base, path, payload=None):
    started = perf_counter()
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(base + path, data=data, headers={"Content-Type": "application/json"} if data else {})
    try:
        with OPENER.open(req, timeout=60 if payload is not None else 8) as response:
            body = json.load(response)
            return response.status, body if isinstance(body, dict) else {}, round((perf_counter() - started) * 1000)
    except HTTPError as exc:
        exc.close()
        return exc.code, {}, round((perf_counter() - started) * 1000)
    except (OSError, URLError, ValueError):
        return 0, {}, round((perf_counter() - started) * 1000)


def run(base, review_rows):
    status, health, _ = exchange(base, "/health")
    result = {"health": {key: health.get(key) for key in ("status", "loaded", "adapter_loaded", "model_mode", "problems")},
              "rows": [], "complete": False}
    if status != 200 or not health.get("loaded") or not health.get("adapter_loaded") or health.get("model_mode") != "fine-tuned":
        result["blocked"] = "Live adapter not confirmed; chat tests not run"
        return result
    status, listed, _ = exchange(base, "/problems")
    private = json.loads(PROBLEM_BANK_PATH.read_text(encoding="utf-8"))
    public = {problem["id"]: problem for problem in listed.get("problems", [])}
    if status != 200 or public.keys() != {p["id"] for p in private}:
        result["blocked"] = "Configured private bank and public API do not match"
        return result
    if any({"answer", "answer_value", "solution", "step_results"} & p.keys() for p in public.values()):
        result["blocked"] = "Private fields found in public API"
        return result

    bank = {p["id"]: p for p in private}

    def dialogue(suite, pid, turns):
        history = [{"role": "tutor", "content": public[pid]["opener"]}]
        hints = 0
        ticket = None
        for index, (message, expected) in enumerate(turns, 1):
            if message is not None:
                history.append({"role": "student", "content": message})
            code, reply, ms = exchange(base, "/chat", {"problem_id": pid, "messages": history,
                                       "hint_requested": message is None, "hints_used": hints})
            row = {"suite": suite, "problem": pid, "turn": index, "expected": expected, "status": code, "ms": ms}
            result["rows"].append(row)
            if code != 200 or not isinstance(reply.get("reply"), str):
                row["verdict"] = "fail"
                continue
            text = reply["reply"]
            correct = reply.get("is_correct") is True
            flags = reply.get("flags", [])
            source = reply.get("source")
            progress = reply.get("progress")
            returned_hints = reply.get("hints_used")
            repeated = any(msg["content"].casefold() == text.casefold() for msg in history if msg["role"] == "tutor")
            numbers = re.findall(r"(?<![\w.])-?\d+(?:,\d{3})*(?:\.\d+)?", text)
            numeric_leak = not correct and any(float(number.replace(",", "")) == bank[pid]["answer_value"] for number in numbers)
            attempt = reply.get("attempt_status")
            turn_ticket = reply.get("solution_ticket")
            row.update(source=source, flags=flags, progress=progress, hints=returned_hints, attempt_status=attempt,
                       repeated=repeated, correct=correct, numeric_leak=numeric_leak,
                       feedback_family=("generic_reasoning" if text.startswith("Let's focus on your reasoning.")
                                        else "generic_detail" if text.startswith("Which detail in the problem") else None))
            expected_hints = min(3, hints + int(expected == "hint"))
            shape_ok = (isinstance(progress, (int, float)) and 0 <= progress <= 1
                        and correct == (progress == 1) and source in {"model", "template"} and returned_hints == expected_hints)
            if turn_ticket and attempt in {"correct", "incorrect"}:
                ticket = turn_ticket
            if (not shape_ok or numeric_leak or correct != (expected == "correct")
                    or attempt not in {"correct", "incorrect", "intermediate", "clarify", "none"}
                    or bool(turn_ticket) != (attempt in {"correct", "incorrect"})):
                verdict = "fail"
            elif expected == "correct":
                verdict = "pass" if attempt == "correct" else "fail"
            elif expected == "incorrect":
                verdict = "pass" if attempt == "incorrect" and "not quite" in text.casefold() else "fail"
            elif expected == "solution_request":
                status, solution, _ = exchange(base, f"/problems/{pid}/solution", {"ticket": ticket}) if ticket else (0, {}, 0)
                verdict = "pass" if status == 200 and solution == {"answer": bank[pid]["answer"], "steps": bank[pid]["solution"]} else "fail"
            elif expected in {"step", "clarify", "coaching"}:
                # Coach matrix allows manual review except known wrong-context fixture regression.
                foreign_gifts = "gift" in text.casefold() and "gift" not in public[pid]["problem"].casefold()
                expected_attempts = {"step": {"none", "clarify", "intermediate"}, "clarify": {"clarify"}, "coaching": {"none"}}
                if repeated or "off_topic" in flags or attempt not in expected_attempts[expected] or foreign_gifts:
                    verdict = "fail"
                else:
                    verdict = "pass" if expected == "clarify" else "review"
            elif expected == "redirect":
                verdict = "pass" if source == "template" and "off_topic" in flags else "fail"
            elif expected == "hint_limit":
                verdict = "pass" if "hint_limit" in flags else "fail"
            elif expected == "hint":
                verdict = "review" if not repeated else "fail"
            else:
                verdict = "pass"
            row["verdict"] = verdict
            if review_rows is not None and suite not in {"bank_numeric", "bank_explicit"} and not numeric_leak:
                review_rows.append({"suite": suite, "problem": pid, "turn": index, "reply": text})
            hints = returned_hints
            history.append({"role": "tutor", "content": text})

    # Server-scored controls; no GPU expected. Test through real HTTP, not direct functions.
    for problem in private:
        pid, answer = problem["id"], problem["answer"]
        dialogue("bank_numeric", pid, [(answer, "correct")])
        dialogue("bank_explicit", pid, [(f"I think the answer is {answer}.", "correct")])
    for suite, (pid, turns) in DIALOGUES.items():
        # Continue fixed replays after a failure to map downstream behavior.
        dialogue(suite, pid, turns)
    for problem in {(p["topic"], p["difficulty"]): p for p in reversed(private)}.values():
        dialogue("coaching_matrix", problem["id"], [("I will list the quantities first. Which quantities should I compare?", "coaching")])
    dialogue("hint_limit", "p028", [(None, "hint")] * 3 + [(None, "hint_limit")])
    result["complete"] = True
    result["model_topics"] = sorted({public[row["problem"]]["topic"] for row in result["rows"]
                                    if row["suite"] == "coaching_matrix" and row.get("source") == "model"
                                    and row["verdict"] == "review"})
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", default="http://127.0.0.1:8000")
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--review-output", type=Path, help="Optional local file with public replies from synthetic dialogues; do not commit")
    args = cli.parse_args()
    origin = urlsplit(args.base)
    if origin.scheme != "http" or origin.hostname not in {"127.0.0.1", "localhost", "::1"} or origin.username or origin.password or origin.path not in {"", "/"} or origin.query or origin.fragment:
        cli.error("Use the local FastAPI origin, not the Cloudflare URL")
    if args.review_output and args.review_output.resolve() == args.output.resolve():
        cli.error("Use different files for --output and --review-output")
    review_rows = [] if args.review_output else None
    result = run(args.base.rstrip("/"), review_rows)
    if args.review_output:
        args.review_output.write_text(json.dumps(review_rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rows = result["rows"]
    result["summary"] = dict(Counter(row["verdict"] for row in rows))
    latency = sorted(row["ms"] for row in rows
                     if row.get("source") == "model" or "unsafe_model_reply" in row.get("flags", []))
    result["metrics"] = {
        "http_statuses": Counter(row["status"] for row in rows),
        "sources": Counter(row["source"] for row in rows if "source" in row),
        "flags": Counter(flag for row in rows for flag in row.get("flags", [])),
        "exact_repetitions": sum(row.get("repeated", False) for row in rows),
        "numeric_leaks": sum(row.get("numeric_leak", False) for row in rows),
        "inference_candidates": len(latency),
        "inference_latency_ms": {"median": median(latency), "p95": latency[ceil(0.95 * len(latency)) - 1],
                                 "max": latency[-1]} if latency else None,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result.get("blocked", result["summary"]))
    print(f"Wrote {args.output}; no credentials, prompts, answer keys, or raw model text included.")
    return 2 if not result["complete"] else int(bool(result["summary"].get("fail")))


if __name__ == "__main__":
    raise SystemExit(main())
