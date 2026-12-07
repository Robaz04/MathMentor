# MathMentor — Task List

## Phase 0 — Project Setup
- [x] **T0.1** Define the project scope and acceptance criteria in `PRD.md`.
- [x] **T0.2** Confirm product direction: English-only application and tutoring; no translation pipeline.
- [x] **T0.3** Isolate prior Indonesian work under `Indonesian_Pipeline/`; keep it unchanged and out of the main pipeline.
- [ ] **T0.4** Confirm Colab T4 access, Google Drive paths, and target RTX 3050 VRAM.
- [ ] **T0.5** Verify MathDial attribution/license requirements and record citation in project documentation.

## Phase 1 — Prepare English Training Data
- [x] **T1.1** Inspect MathDial train schema: 2,262 rows, 1,035 unique qids; source retained under `data/raw/`.
- [x] **T1.2** Build `ml/prepare_mathdial.py`; all 2,262 rows parsed with no schema/role issues.
- [x] **T1.3** Preserve answer-leak heuristic flags as metadata; 540 source rows flagged, all retained.
- [x] **T1.4** Split source rows by `qid` (seed 42, 90/10): 931 train qids / 104 validation qids; no overlap; supplied test split not used.
- [x] **T1.5** Convert dialogs into 11,186 train and 1,246 validation Teacher-turn examples; loss is masked on prompt/non-Teacher tokens in the training notebook.
- [x] **T1.6** Save prepared datasets, split manifest, and preprocessing report under `data/processed/mathdial_english_v1/`, separate from `Indonesian_Pipeline/`.
- [x] **T1.7** Validate split disjointness, row/qid counts, schema, and parseable targets; verify token-length and training-mask checks in the Colab notebook before training.

**Deliverables:** prepared train/validation dataset, split manifest, validation report, and reproducible preprocessing notebook/script.

## Phase 2 — Main Model Training
- [x] **T2.1** Complete 100-row QLoRA technical pilot; preserve it as a separate pipeline experiment, not the main model.
- [ ] **T2.2** Create the main English QLoRA notebook using the prepared full training partition and qid-held-out validation partition.
- [ ] **T2.3** Run QLoRA training on Colab T4; save resumable full checkpoints approximately every 100 micro-batch iterations, adapter, training arguments, and train/validation loss.
- [ ] **T2.4** Confirm training completed and inspect loss/validation metrics for obvious failure, NaNs, or under-training.
- [ ] **T2.5** Run a small English generation smoke test with the main adapter.
- [ ] **T2.6** Test quantized local inference on RTX 3050; record VRAM, RAM, and latency, or document fallback constraints.

**Deliverables:** main adapter, checkpoints, metrics, and a reproducible training notebook.

## Phase 3 — Lightweight Model Evaluation
- [ ] **T3.1** Compare base and fine-tuned outputs on a small paired set with identical English prompts and context.
- [ ] **T3.2** Manually review relevance, English fluency, tutoring usefulness, repetition, and answer leakage.
- [ ] **T3.3** Smoke-test direct-answer requests and instruction-override prompts.
- [ ] **T3.4** Record sample size, examples of failure, source-data limitations, and evaluation caveats; make no broad safety or superiority claims.

**Deliverable:** concise evaluation notes and side-by-side examples.

## Phase 4 — Backend (FastAPI)
- [ ] **T4.1** Create FastAPI skeleton, localhost CORS, and `GET /health` with active model and inference mode.
- [ ] **T4.2** Load the main adapter at startup and implement local inference.
- [ ] **T4.3** Implement `GET /problems` and `GET /problems/{id}` without exposing answers or solutions.
- [ ] **T4.4** Implement `POST /chat` with hidden solution context, English tutoring policy, and staged hints.
- [ ] **T4.5** Refuse direct final-answer requests and redirect the student to a reasoning step.
- [ ] **T4.6** Implement answer/progress heuristics, answer-leak checks, at most two retries, and safe English template fallback.
- [ ] **T4.7** Handle timeouts/errors, avoid logging hidden solutions, and test endpoints.

## Phase 5 — Frontend (React + Tailwind)
- [ ] **T5.1** Set up routing, mobile-first layout, session state, and `localStorage`; English-only UI.
- [ ] **T5.2** Build home page and difficulty selection.
- [ ] **T5.3** Build tutor workspace: problem, chat, up to three hints, progress, loading/error, and three-problem flow.
- [ ] **T5.4** Build session summary: score, hints, duration, completed problems, and clearly labeled heuristic interpretation.
- [ ] **T5.5** Build About/Guide and server/model status.
- [ ] **T5.6** Test responsive layout at 360px, tablet, and desktop widths.

## Phase 6 — Integration and Delivery
- [ ] **T6.1** Run an end-to-end three-problem session at each available difficulty.
- [ ] **T6.2** Test final-answer leakage, instruction overrides, errors, and template fallback.
- [ ] **T6.3** Fix issues and write README with setup, run instructions, hardware needs, and limitations.
- [ ] **T6.4** Prepare demo/report covering data processing, training, evaluation, application, and limitations.

## Definition of Done
- English MathDial train data is prepared reproducibly with a qid-disjoint validation split and preprocessing report.
- Main QLoRA adapter and train/validation loss artifacts are saved separately from pilot/Indonesian work.
- Lightweight paired evaluation and limitations are documented.
- Local app completes a three-problem session and clearly reports model/fallback mode.
- README and demo materials are ready.
