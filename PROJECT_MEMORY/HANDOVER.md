# CORTEXX-TRANSFORMERS — Handover & Next Action

**Current State:** OpenCode Groups 1–3 complete and locally verified. **HEAD:** `d1a2364924bd377a9ba57c7544da3ba6013f2e92` (`d1a2364`, M2.4.6 scientific benchmark), preceded by `71aa5e6a68ea393d2af4ec42d6d2abefc2d70fed` (`71aa5e6`, M2.3 retrieval integration) and `713bd7baf18049ef5f79ec54b2feab878101b31c` (`713bd7b`, HEAD dependency repair). All three commits are local; **nothing pushed** (branch has no upstream; `origin` has no ref for this branch). The `PROJECT_MEMORY` reconciliation for Groups 1–3 is written to the working tree (5 documents) and is **deliberately NOT staged or committed** — awaiting user review. `M2.4.18` remains **`NOT_STARTED`** (awaiting explicit user authorization).

**Repository:** `E:\CORTEXX-TRANSFORMERS` (verified `git rev-parse --show-toplevel` → `E:/CORTEXX-TRANSFORMERS`) · **Branch:** `feat/scientific-data-pipeline-sprint-2` · **HEAD:** `d1a2364924bd377a9ba57c7544da3ba6013f2e92` · **Staging area:** empty (the five updated `PROJECT_MEMORY` documents are unstaged working-tree modifications)

**Handover Lease:** OpenCode has executed Groups 1–3 and this reconciliation; lease released (`AGENT_STATE.json` → `OPENCODE_GROUPS_1_3_COMPLETE_AWAITING_USER_REVIEW`). Next authorized IDE in sequence: **Cline** — only after the user reviews/commits the `PROJECT_MEMORY` changes and OpenCode's handover is confirmed here and in `AGENT_STATE.json`.

---

## 1. Exact Next Action

1. **User reviews the five modified `PROJECT_MEMORY` documents** (`PROJECT_STATE.md`, `TASK_GRAPH.json`, `HANDOVER.md`, `AGENT_STATE.json`, `EVIDENCE_INDEX.md`) as working-tree changes, then decides whether to commit them (this task explicitly forbids staging/committing them).
2. **Outstanding decisions (user only):**
   - Whether to **push** the three local commits (`713bd7b`, `71aa5e6`, `d1a2364`) — no upstream is configured for this branch.
   - **Disposition of the 10 untracked scratch files** — audit completed (inspection only: SHA-256, size, timestamps, content, classification recorded in the delivery report). None were deleted, modified, staged, renamed, moved or committed.
   - Whether to authorize **`M2.4.18`** (Independent Unseen Holdout Evaluation).
3. When `M2.4.18` is authorized: preserve all committed files unchanged unless a specific authorized fix milestone is opened, keep all pre-existing untracked files intact, and evaluate against a fresh independent unseen holdout without leaking M2.4.18 examples back into remediation datasets.

## 2. Strict Sequential Cross-IDE Protocol

All IDEs working in `E:\CORTEXX-TRANSFORMERS` must follow this strict sequence — **never run in parallel**:

1. **Antigravity** completed its milestone (`M2.4.17` commit `e457435` + `PROJECT_MEMORY` Phase 1) and released the lease (`COMPLETED_HANDOVER_READY`). *(Done)*
2. **OpenCode** executed Groups 1–3 (`713bd7b` HEAD repair, `71aa5e6` M2.3 retrieval, `d1a2364` M2.4.6 benchmark) plus this `PROJECT_MEMORY` reconciliation; handover recorded in `AGENT_STATE.json`. *(Done — pending user review of the memory changes)*
3. **Cline** may start **only after** the user reviews/commits the `PROJECT_MEMORY` changes and OpenCode's handover is recorded in `AGENT_STATE.json` and `HANDOVER.md`.

## 3. Mandatory Startup Checklist for the Next IDE Session

1. Read `PROJECT_MEMORY/PROJECT_STATE.md`, `PROJECT_MEMORY/HANDOVER.md`, `PROJECT_MEMORY/AGENT_STATE.json`, and `PROJECT_MEMORY/TASK_GRAPH.json`.
2. Verify repository identity is `E:\CORTEXX-TRANSFORMERS` (not `E:\CORTEXX-TRANSFORMER`), branch is `feat/scientific-data-pipeline-sprint-2`, and HEAD is `d1a2364924bd377a9ba57c7544da3ba6013f2e92` or a descendant (commits `e4574353f6d9221dc201359a7fb52c90ef09faf5`, `713bd7baf18049ef5f79ec54b2feab878101b31c`, `71aa5e6a68ea393d2af4ec42d6d2abefc2d70fed`, `d1a2364924bd377a9ba57c7544da3ba6013f2e92` must be ancestors of or equal to `HEAD`).
3. Verify the 7 M2.4.17 SHA-256 hashes and the Group 1–3 file/commit hashes in `PROJECT_MEMORY/EVIDENCE_INDEX.md` remain intact before starting new work.
4. Confirm `git diff --cached --name-only` is empty and preserve all pre-existing tracked modifications and untracked files (including the 10 scratch files) unless explicitly authorized.
