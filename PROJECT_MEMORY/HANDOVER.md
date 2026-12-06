# CORTEXX-TRANSFORMERS — Handover & Next Action

**Current State:** `M2.4.17` is **`VERIFIED_COMPLETE`** (`PASS`, committed at `e4574353f6d9221dc201359a7fb52c90ef09faf5`; push NOT performed). `M2.4.18` is **`NOT_STARTED`**.

**Handover Lease:** Released by Antigravity (`ANTIGRAVITY_HANDOVER_READY`). Next authorized IDE in sequence: **OpenCode** (only after explicit user authorization).

---

## 1. Exact Next Action

1. **Wait for explicit user authorization** before starting `M2.4.18` (Independent Unseen Holdout Evaluation) or pushing commits (`e457435` and `PROJECT_MEMORY` commit remain local only).
2. When authorized for `M2.4.18`, preserve the 7 M2.4.17 files unchanged unless a specific authorized fix milestone is opened, keep all pre-existing tracked/untracked files intact, and evaluate against a fresh independent unseen holdout without leaking M2.4.18 examples back into remediation datasets.

## 2. Strict Sequential Cross-IDE Protocol

All IDEs working in `E:\CORTEXX-TRANSFORMERS` must follow this strict sequence — **never run in parallel**:

1. **Antigravity** completes its milestone, verifies hashes/tests, updates `PROJECT_MEMORY/`, and marks `AGENT_STATE.json` `COMPLETED_HANDOVER_READY`. *(Done)*
2. **OpenCode** may start **only after** Antigravity handover is confirmed here and in `AGENT_STATE.json`, and must claim the lease in `AGENT_STATE.json` before editing and release it upon completion.
3. **Cline** may start **only after** OpenCode completes its work and records its handover in `AGENT_STATE.json` and `HANDOVER.md`.

## 3. Mandatory Startup Checklist for the Next IDE Session

1. Read `PROJECT_MEMORY/PROJECT_STATE.md`, `PROJECT_MEMORY/HANDOVER.md`, `PROJECT_MEMORY/AGENT_STATE.json`, and `PROJECT_MEMORY/TASK_GRAPH.json`.
2. Verify repository identity is `E:\CORTEXX-TRANSFORMERS` (not `E:\CORTEXX-TRANSFORMER`), branch is `feat/scientific-data-pipeline-sprint-2`, and M2.4.17 commit `e4574353f6d9221dc201359a7fb52c90ef09faf5` is an ancestor of (or at) `HEAD`.
3. Verify the 7 M2.4.17 SHA-256 hashes in `PROJECT_MEMORY/EVIDENCE_INDEX.md` remain intact before starting new work.
4. Confirm `git diff --cached --name-only` is empty and preserve all pre-existing tracked modifications and untracked files.
