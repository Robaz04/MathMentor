# MathMentor — Product Requirements Document

Version 1.0 · 5 December 2026 · Mini deep learning project

## 1. Purpose

MathMentor is a local web-based intelligent tutoring system that guides middle-school students through arithmetic word problems using a Socratic tutoring style. The tutor should help students reason through a problem with staged prompts rather than immediately giving the final answer.

Project goals:
1. Prepare the English MathDial training split for supervised fine-tuning and train Qwen2.5-Math-1.5B with QLoRA.
2. Build a working local application that demonstrates the trained model in a complete tutoring session.
3. Demonstrate a practical deep-learning workflow: data preprocessing, training, validation loss, adapter inference, and a small qualitative evaluation.

The project demonstrates an applied ML system. It does not claim improved student learning or research-grade model performance.

## 2. Users and Use Case

- Primary users: middle-school students.
- Content: arithmetic word problems, grouped into easy, medium, and hard levels.
- Session: student enters a name, selects a difficulty, solves three problems with the tutor, and sees a session summary.
- All user-facing content, application UI, tutoring prompts, documentation for the demo, and evaluation examples are in English.

## 3. Scope

### In scope
- Use the original English MathDial training split; no translation pipeline or Indonesian-language product mode.
- Preprocess all 2,262 MathDial training rows, retain source-quality/leakage heuristic flags as metadata, and report limitations. Do not silently discard flagged rows.
- Split training and validation by `qid` to prevent conversations for one problem appearing in both splits. Do not use the supplied MathDial test split for training or validation because `qid` overlap with train was observed.
- Fine-tune Qwen2.5-Math-1.5B with QLoRA on Google Colab T4.
- Local application using FastAPI, React, and Tailwind.
- Three arithmetic word problems per selected difficulty; staged hints, chat, progress, and a session summary.
- Lightweight evaluation sufficient for a mini project: train/validation loss, a small paired base-versus-adapter sample, and documented limitations.

### Out of scope
- Indonesian UI, Indonesian tutoring, and translation of MathDial.
- Public deployment, accounts, and server-side database.
- Subjects beyond arithmetic word problems.
- Research-grade benchmarking, broad claims of model superiority, and claims of improved learning outcomes.

### Future work
- Curate a higher-quality tutoring corpus and address source answer leaks/errors.
- Expand evaluation and run user studies.
- Test larger models or additional training methods.

## 4. Product Decisions and Assumptions

| Decision | Status |
|---|---|
| Product language is English only | Locked |
| Base model is Qwen2.5-Math-1.5B; main fine-tuning uses QLoRA 4-bit on Colab T4 | Locked |
| Use all 2,262 rows from MathDial train; retain heuristic flags as metadata and report them | Locked |
| Split train/validation by `qid`; do not use the supplied test split | Locked |
| App runs locally without login; name and session state are stored in browser `localStorage` | Locked |
| Target inference machine: RTX 3050, 12th-gen i5, 16 GB RAM; exact GPU VRAM must be recorded | Assumption to verify |
| Use a clearly labeled template fallback if local model inference is unavailable | Locked |
| One subject: arithmetic word problems, with easy/medium/hard levels | Locked |
| One session contains three problems | Locked |
| Difficulty classification may use a simple heuristic based on solution steps; validate the available problem bank | MVP assumption |
| Initial problem bank: 30–50 English problems, approximately balanced across difficulty, manually checked | MVP assumption |
| Progress and correctness are rule-based heuristics, not validated measures of learning | Locked |
| Per-problem score: `max(0, 100 - 15 * hints_used - 5 * incorrect_answers)` | MVP assumption |

## 5. Functional Requirements

### 5.1 Home
- Collect a student name; reject an empty value with a clear English message.
- Persist the name and session state in `localStorage`.
- No language selector; the application is English-only.

### 5.2 Session setup
- Let the student choose easy, medium, or hard.
- Show only difficulty levels with available problems.
- Create a session of three problems at the selected level.

### 5.3 Tutor workspace
- Responsive layout: problem, progress, and chat; split-screen on desktop and stacked on mobile.
- Provide up to three staged hints per problem. Hints must not intentionally reveal the final answer.
- Keep tutor messages in English. An out-of-language message may receive a short English reminder to use English.
- Do not reveal the final answer in chat. Offer an explicit **View solution** action after a graded attempt, correct or incorrect. Show the bank's worked solution without changing the score or marking an incorrect attempt correct.
- Determine answer correctness and progress with MVP rule-based checks where feasible.
- Show loading, friendly errors, and retry controls.
- Move to the next problem or show the summary after the third problem.

### 5.4 Session summary
- Show average score, hints used, problems completed, and session duration.
- Give a rule-based interpretation: Strong (80+), Developing (50–79), or Keep Practicing (<50), with a short suggestion.
- Label the summary as session performance, not a diagnosis of student understanding.

### 5.5 About and status
- Explain how to use the app and the Socratic tutoring approach.
- Show `GET /health` status, active model, and inference mode (fine-tuned, base, or template fallback).

## 6. Data and Model

### 6.1 Data preparation
1. Read only the MathDial training source for model development. Record schema, row count, unique `qid` count, attribution/license information, and known overlap with the supplied test split.
2. Preserve the original English text; do not translate.
3. Validate required fields, conversation markers, speaker roles, non-empty text, and row/qid consistency. Report invalid rows and handle them explicitly rather than silently dropping them.
4. Preserve answer-leak/source-quality heuristic flags as metadata. Include flagged examples in the prepared corpus under the agreed all-rows policy; note that this may teach undesirable behavior.
5. Create a deterministic train/validation split grouped by `qid` (target approximately 90/10). Save split manifests and seed.
6. Convert each conversation into supervised chat examples. Calculate loss only on Teacher/assistant response tokens; prior turns provide context.
7. Save prepared datasets, validation report, split manifest, and reproducible preprocessing configuration in a new English pipeline directory, separate from `Indonesian_Pipeline/`.
8. Keep the held-out validation qids out of training. Do not read the supplied test split for tuning or training.

### 6.2 Training and inference
- Base model: `Qwen/Qwen2.5-Math-1.5B`.
- QLoRA 4-bit NF4; pilot starting point: rank 16, alpha 32, dropout 0.05, target linear layers.
- Initial learning rate around `2e-4`, 1–3 epochs, and sequence length around 1024; select final settings based on T4 feasibility and validation loss.
- Train the main adapter from the full prepared training partition. Pilot artifacts remain separate and are not overwritten.
- Save adapter, tokenizer/configuration as required, checkpoints, training arguments, and train/validation loss metrics to Google Drive and the project model folder.
- Test quantized local inference on the target RTX 3050 machine. Record actual VRAM, RAM, and latency where available.
- If local adapter inference is unavailable, use the clearly labeled template fallback.

## 7. Evaluation

Evaluation is a practical smoke test for this mini project, not a benchmark study.

- Report training and validation loss and whether training completed.
- Generate a small set of paired English tutoring prompts using identical context and decoding for the base model and fine-tuned adapter.
- Manually review a modest sample for relevance to the student's latest step, English fluency, tutoring usefulness, repetition, and final-answer leakage.
- Include a few direct-answer/adversarial prompts as smoke tests.
- Report known data flags, observed failures, sample size, and the limits of automatic checks. Do not claim that the model is generally superior or safe based on this small evaluation.

## 8. Architecture and API

`React (localhost:5173) --HTTP/JSON--> FastAPI (localhost:8000) --> local model + adapter`

The backend is stateless. Correct answers and solution keys must never be sent to the browser.

- `GET /health` → server status, model name, and inference mode.
- `GET /problems?difficulty=` → problems without answers or solutions.
- `GET /problems/{id}` → problem details without answer or solution.
- `POST /chat` accepts `problem_id`, `messages`, `hints_used`, and `hint_requested`.
- Chat response includes `reply`, `is_correct`, `progress`, and `hints_used`.
- Backend builds the prompt from the public problem, English tutor policy, relevant conversation, checked step observations, and hint stage. Final answer and worked solution stay out of the model prompt.
- Leakage protection: tutor instructions, answer-aware output checks where feasible, at most two regeneration attempts, then a safe English template hint.
- Language consistency checks are heuristic; all fallback and error messages remain in English.

## 9. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Source conversations contain answer leaks or math errors | Keep flags, document limitations, use backend answer protection, and review outputs |
| Tutor output is irrelevant, repetitive, or gives the answer | Prompt constraints, bounded generation, backend checks, regeneration, and template fallback |
| Validation loss improves while tutoring quality remains weak | Include a small qualitative review and avoid equating loss with product quality |
| T4 memory/time constraints | Use QLoRA, sequence-length limits, checkpoints, and resume support |
| Target RTX 3050 cannot host the model | Test quantized inference; use a clearly identified fallback if needed |
| Heuristic progress/score misrepresents understanding | Label as session indicators, not validated educational assessment |
| Scope grows | Keep the MVP to English arithmetic word problems and three-problem sessions |

## 10. Definition of Done

- Reproducible preprocessing consumes the full MathDial training source, creates a qid-grouped train/validation split, and reports validation/flag counts.
- Main QLoRA adapter, checkpoints, and train/validation loss artifacts are saved separately from the pilot and Indonesian pipeline.
- A small English base-versus-fine-tuned review and its limitations are documented.
- Local app completes a three-problem session from start to summary.
- Direct-answer and instruction-override cases are smoke-tested; safe fallback behavior is available.
- The trained adapter runs locally in quantized mode, or the app clearly reports and uses template fallback.
- README, final PRD/task list, run instructions, and demo materials are available.
