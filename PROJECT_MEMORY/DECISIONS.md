# CORTEXX-TRANSFORMERS — Append-Only Decisions Log

> **Rule:** Entries in this file are append-only. Never rewrite or delete historical decisions; append a superseding entry if a decision changes.

---

## [2026-12-06] D-001: Host Hook Repair (`endor-labs-agent-kit`) via Native Python 3.11
- **Context:** `run_command` on Windows was blocked by `jsonhook__hooks_PreToolUse_0_0` calling bare `bash`, which resolved to `C:\WINDOWS\system32\bash.EXE` (WSL `docker-desktop`, missing `/bin/bash`). Additionally, `python3` resolved to the 0-byte `WindowsApps\python3.EXE` Store stub.
- **Decision:** Extracted the 4 shell hooks in `C:\Users\fix\.gemini\config\plugins\endor-labs-agent-kit\hooks\` into native Python modules (`enforce_agent_api.py`, `check_dep_install.py`, `check_manifest_edit.py`, `suggest_endor_tools.py`) invoked via verified Python `3.11.9` (`C:\Users\fix\AppData\Local\Programs\Python\Python311\python.EXE`) with fail-closed JSON/exit guards, preserving all security enforcement and leaving `E:\CORTEXX-TRANSFORMERS` untouched.
- **Backup:** `C:\Users\fix\.gemini\backups\endor-labs-agent-kit-20261206T074900`

## [2026-12-06] D-002: Remove Standalone BOW / `tok_cov` Support Promotion (Gate 1 P0)
- **Decision:** Removed standalone symmetric token-overlap / `tok_cov` promotion routes in `brain/science/alignment.py` (`align_claim_to_evidence()`). Support requires explicit directional relation alignment (Path A), validated attribute/measurement alignment with pre-predicate subject alignment (Path B), or strict copular/process alignment (Path C). Unknown or unmodeled predicates abstain conservatively.
- **Evidence:** `M2.4.17_IMPLEMENTATION_REPORT.md` §4; `0` false supports on M2.4.15 (`160` cases / `213` claims) and `SEC-08` `PASS`.

## [2026-12-06] D-003: Section 3.4 Reversed-Relation Policy (`H15-CAU-03a` vs `PRECEDES`)
- **Decision:** Role swaps return `CONTRADICTED` only for `PRECEDES`, explicit conversion/motion (`converted`, `arrived`, `precipitated`), and asymmetric biochemical modification (`REL:phosphorylat`, `REL:dephosphorylat`). Swapped `CAUSES`, `TRANSFER`, `COMP:*`, and other `REL:*`/`RAW:*` verbs abstain as `INSUFFICIENT_EVIDENCE` (preserving `tests/brain/test_validation.py` contract; yields 1 intentional abstention `H15-CAU-03a` vs raw M2.4.15 label).
- **Evidence:** `M2.4.17_IMPLEMENTATION_REPORT.md` §4.4, §8.

## [2026-12-06] D-004: Total `ClaimKind` Resolution & Veto-Only NLI (Gate 2 P0)
- **Decision:** Clamped `MISSING_DATA` prior to NLI invocation (`UnboundLocalError` eliminated for `H15-PRV-06`/`H15-PRV-08`), implemented deterministic mapping for all declared and custom non-blank `DraftClaim.kind` values (`FORECAST`, `HYPOTHESIS`, `SPECULATION`, etc.), preserved `original_kind`, capped non-fact claims at `PARTIALLY_SUPPORTED` / `MODEL_INTERPRETATION`, and kept NLI strictly veto-only.
- **Evidence:** `M2.4.17_IMPLEMENTATION_REPORT.md` §5; `ClaimKind` matrix `60/60 PASS`, boundary `ValidationError` probes `12/12 PASS`.

## [2026-12-06] D-005: Uniform Affine Temperature Normalization & C-Rate Separation (Gate 3 P1)
- **Decision:** Preserved uniform affine temperature conversion `T_K = T_C + 273.15` while isolating battery `c_rate` (`0.1 C`) from Celsius (`temperature_k`), plus interval/qualifier/unit boundary fixes and `@lru_cache(maxsize=512)` on immutable clause decomposition.
- **Evidence:** `M2.4.17_IMPLEMENTATION_REPORT.md` §6, §9, §11 (`8/8` temp probes, `160/160` cold/warm `model_dump` equality).

## [2026-12-06] D-006: Sequential Cross-IDE Handover & No Unsolicited Instruction Files
- **Decision:** Enforce strict sequential IDE execution (`Antigravity -> OpenCode -> Cline`, never parallel). Because `AGENTS.md`, `GEMINI.md`, `CLAUDE.md`, `.clinerules`, `opencode.json`, `OPENCODE.md`, and `.opencode/` did not pre-exist in `E:\CORTEXX-TRANSFORMERS`, none were created; cross-IDE coordination lives in `PROJECT_MEMORY/`.
- **Evidence:** Preflight file inventory at `2026-12-06T19:40:16+05:30`.

## [2026-12-06] D-007: Controlled Commit of M2.4.17 Seven Authorized Files (`e457435`)
- **Decision:** Under explicit user authorization, staged and committed ONLY the 7 verified M2.4.17 files (`brain/science/ir.py`, `brain/science/measurements.py`, `brain/science/decompose.py`, `brain/science/alignment.py`, `brain/science/verifier.py`, `brain/science/validator.py`, `tests/brain/test_validation.py`) on `feat/scientific-data-pipeline-sprint-2` as commit `e4574353f6d9221dc201359a7fb52c90ef09faf5` (parent `bc24c99de8005eed74a9d116349fce483d012509`, message `feat(brain): complete M2.4.17 scientific validator remediation`). Push NOT performed. All unrelated tracked and untracked files preserved unstaged.
- **Evidence:** `git show --stat --oneline HEAD` (`7 files changed, 10543 insertions(+)`), `git cat-file blob HEAD:<file>` SHA-256 hashes match manifest `post_edit_hashes` 7/7.

---

## [2026-12-06] D-008: M2.4.17 Narrative Reports — Location `UNKNOWN` (F-B Reconciliation, append-only note to D-002–D-005)
- **Context:** The Final Repository & Project Handover Readiness Audit (finding F-B) established that `M2.4.17_IMPLEMENTATION_REPORT.md` and `GATE_RESULT.md`, cited as evidence in D-002–D-005, are absent from the worktree and from all git history (`git rev-list --all --objects`: no match). Their recorded locations are external paths under `C:\Users\fix\.gemini\antigravity\...`, documented in `PROJECT_MEMORY/EVIDENCE_INDEX.md` §4.
- **Decision:** No external location was accessed during reconciliation (task restriction); existence at the recorded paths and contents of both reports are recorded as `UNKNOWN`. D-002–D-005 remain historically accurate as written (append-only) — their independently verifiable components (git blob SHA-256 hashes, test counts, command exit codes recorded in `EVIDENCE_INDEX.md` §§2–3) do not depend on the unavailable narrative reports. No report contents were fabricated or claimed verified.
- **Evidence:** `git rev-list --all --objects` (no match); `git grep -in -e M2.4.17_IMPLEMENTATION_REPORT -e GATE_RESULT` reference inventory: bare-name citations in DECISIONS ×4, EVIDENCE_INDEX ×3, PROJECT_STATE ×1, RESOURCE_LEDGER ×1; full recorded external paths also in `EVIDENCE_INDEX.md` §4, `HISTORY/M2.4.17_VERIFIED_SNAPSHOT.md` (immutable, unchanged), and `TASK_GRAPH.json` evidence arrays (unchanged — outside authorized scope).
