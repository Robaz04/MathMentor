"""Prepare English MathDial train rows for grouped QLoRA training.

Creates qid-disjoint train/validation JSONL files. Each output record is one
Teacher response with preceding conversation as context. Source rows are never
silently discarded; validation issues and heuristic flags are reported.
"""
from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

TURN_RE = re.compile(r"^\s*([^:|]+):\s*(?:\(([^)]*)\))?\s*(.*)$", re.S)
REQUIRED_FIELDS = ("qid", "question", "ground_truth", "conversation")


def parse_conversation(text: str) -> list[dict[str, str]]:
    turns = []
    for raw in str(text).split("|EOM|"):
        raw = raw.strip()
        if not raw:
            continue
        match = TURN_RE.match(raw)
        if not match:
            turns.append({"speaker": "unknown", "role": "unknown", "tag": "", "content": raw})
            continue
        speaker, tag, content = match.groups()
        speaker = speaker.strip()
        role = "assistant" if speaker.casefold() == "teacher" else "user"
        turns.append({
            "speaker": speaker,
            "role": role,
            "tag": (tag or "").strip(),
            "content": content.strip(),
        })
    return turns


def answer_leak_flag(row: dict[str, Any], turns: list[dict[str, str]]) -> bool:
    """Conservative metadata-only flag; never used to filter a row."""
    answer = str(row.get("ground_truth", "")).strip()
    # MathDial often appends the numeric answer on the last line. Flag only
    # exact short final-answer tokens occurring in a Teacher turn.
    candidates = re.findall(r"(?:^|\n)\s*([-+]?(?:\d+(?:\.\d+)?|\$\s*\d+(?:\.\d+)?))\s*$", answer)
    if not candidates:
        return False
    final = candidates[-1].replace("$", "").strip()
    if len(final) > 20:
        return False
    token = re.compile(r"(?<![\w.])" + re.escape(final) + r"(?![\w.])")
    return any(t["role"] == "assistant" and token.search(t["content"]) for t in turns)


def records_for_row(row: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
    issues = []
    for field in REQUIRED_FIELDS:
        if field not in row or row[field] is None or str(row[field]).strip() == "":
            issues.append(f"missing_or_empty:{field}")
    qid = str(row.get("qid", "")).strip()
    if not qid:
        qid = "__missing_qid__"
        issues.append("missing_qid")
    turns = parse_conversation(str(row.get("conversation", "")))
    if not turns:
        issues.append("no_parsed_turns")
    if any(t["role"] == "unknown" for t in turns):
        issues.append("unparsed_turn")
    if not any(t["role"] == "assistant" for t in turns):
        issues.append("no_teacher_turn")

    leak = answer_leak_flag(row, turns)
    examples = []
    history: list[dict[str, str]] = []
    for index, turn in enumerate(turns):
        if turn["role"] == "assistant" and turn["content"]:
            messages = [
                {"role": "system", "content": "You are a patient math tutor for middle-school students. Guide the student step by step with relevant questions and hints. Do not give the final answer immediately."},
                {"role": "user", "content": "Problem: " + str(row.get("question", "")).strip()},
                *history,
            ]
            if any(m["role"] == "user" for m in history):
                examples.append({
                    "qid": qid,
                    "source_row_qid": row.get("qid"),
                    "turn_index": index,
                    "messages": messages,
                    "target": turn["content"],
                    "source_quality_flags": {
                        "teacher_answer_leak_heuristic": leak,
                        "has_unparsed_turn": any(t["role"] == "unknown" for t in turns),
                        "source_row_issues": issues,
                    },
                })
        if turn["role"] in ("assistant", "user") and turn["content"]:
            content = ("[" + turn["tag"] + "] " if turn["tag"] else "") + turn["content"]
            history.append({"role": turn["role"], "content": content})
    if not examples:
        issues.append("no_supervised_teacher_example")
    return examples, issues


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=Path("data/raw/train.jsonl"))
    parser.add_argument("--output", type=Path, default=Path("data/processed/mathdial_english_v1"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--validation-fraction", type=float, default=0.1)
    args = parser.parse_args()
    if not 0 < args.validation_fraction < 1:
        raise SystemExit("validation-fraction must be between 0 and 1")
    if not args.input.exists():
        raise SystemExit(f"Input not found: {args.input}")

    source_rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()]
    qids = sorted({str(row.get("qid", "__missing_qid__")) for row in source_rows})
    rng = random.Random(args.seed)
    rng.shuffle(qids)
    val_count = max(1, round(len(qids) * args.validation_fraction))
    val_qids = set(qids[:val_count])
    train_qids = set(qids[val_count:])
    assert train_qids.isdisjoint(val_qids)

    train_examples: list[dict[str, Any]] = []
    val_examples: list[dict[str, Any]] = []
    issue_counts: Counter[str] = Counter()
    source_leak_rows = 0
    no_examples_rows = 0
    per_qid_rows: Counter[str] = Counter()

    for row in source_rows:
        examples, issues = records_for_row(row)
        issue_counts.update(issues)
        source_qid = str(row.get("qid", "__missing_qid__"))
        per_qid_rows[source_qid] += 1
        parsed = parse_conversation(str(row.get("conversation", "")))
        leak = answer_leak_flag(row, parsed)
        source_leak_rows += int(leak)
        no_examples_rows += int(not examples)
        (val_examples if source_qid in val_qids else train_examples).extend(examples)

    # Keep all source rows represented in the report. Missing qids cannot be
    # grouped safely, so fail rather than put them into an arbitrary split.
    if "__missing_qid__" in train_qids or "__missing_qid__" in val_qids:
        raise SystemExit("Rows without qid found; fix/inspect source before splitting.")
    assert {e["qid"] for e in train_examples}.issubset(train_qids)
    assert {e["qid"] for e in val_examples}.issubset(val_qids)
    assert {e["qid"] for e in train_examples}.isdisjoint({e["qid"] for e in val_examples})

    args.output.mkdir(parents=True, exist_ok=True)
    write_jsonl(args.output / "train.jsonl", train_examples)
    write_jsonl(args.output / "validation.jsonl", val_examples)
    (args.output / "split_manifest.json").write_text(json.dumps({
        "seed": args.seed,
        "validation_fraction_requested": args.validation_fraction,
        "validation_qids": sorted(val_qids),
        "train_qids": sorted(train_qids),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {
        "input": str(args.input),
        "source_rows": len(source_rows),
        "source_unique_qids": len(qids),
        "source_duplicate_qid_rows": len(source_rows) - len(qids),
        "source_rows_answer_leak_heuristic_flagged": source_leak_rows,
        "source_rows_without_training_examples": no_examples_rows,
        "validation_fraction_requested": args.validation_fraction,
        "train_qid_count": len(train_qids),
        "validation_qid_count": len(val_qids),
        "train_source_row_count": sum(v for k, v in per_qid_rows.items() if k in train_qids),
        "validation_source_row_count": sum(v for k, v in per_qid_rows.items() if k in val_qids),
        "train_supervised_examples": len(train_examples),
        "validation_supervised_examples": len(val_examples),
        "train_validation_qid_overlap": sorted({e["qid"] for e in train_examples} & {e["qid"] for e in val_examples}),
        "issue_counts": dict(issue_counts),
        "policy": "Retain all source rows; flags are metadata, not filters. Rows with no parseable supervised target are reported and yield no training example.",
    }
    (args.output / "preprocessing_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
