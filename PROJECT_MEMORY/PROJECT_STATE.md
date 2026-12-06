# CORTEXX-TRANSFORMERS — Verified Project State

- **Last Verified:** `2026-12-06T21:28:57+05:30`
- **Repository Root:** `E:\CORTEXX-TRANSFORMERS` (verified via `git rev-parse --show-toplevel`: `E:/CORTEXX-TRANSFORMERS`)
- **Branch:** `feat/scientific-data-pipeline-sprint-2`
- **Current Commit HEAD:** `8fb14cbaff2768ab3bda58b588bfa71f5ab4b32c` (`8fb14cb`, parent `d1a2364924bd377a9ba57c7544da3ba6013f2e92`, message: `docs: reconcile project memory after M2.3 and M2.4.6`, push NOT performed) — Memory Graph reconciliation for Groups 1–3, committed locally
- **Local Commit History (newest first, all local / none pushed):** `8fb14cb` (PROJECT_MEMORY reconciliation) → `d1a2364` (Group 3 — M2.4.6 benchmark) → `71aa5e6` (Group 2 — M2.3 retrieval integration) → `713bd7b` (Group 1 — HEAD dependency repair) → `8ddf824` (persistent project memory graph) → `e457435` (M2.4.17 validator remediation)
- **Staged Diff (`git diff --cached --name-only`):** Empty (`[]`) — the five `PROJECT_MEMORY` reconciliation documents are **committed locally** in `8fb14cbaff2768ab3bda58b588bfa71f5ab4b32c` (`docs: reconcile project memory after M2.3 and M2.4.6`); tracked working tree clean; not pushed; the 10 untracked scratch files remain preserved and untouched
- **Active Milestone State:** `M2.3` = **`VERIFIED_COMPLETE`** (local commit `71aa5e6`) | `M2.4.6` = **`VERIFIED_COMPLETE`** (local commit `d1a2364`) | `M2.4.17` = **`VERIFIED_COMPLETE`** (`PASS`, commit `e457435`) | `M2.4.18` = **`NOT_STARTED`** (awaiting explicit user authorization)

---

## 1. Milestone Status Summary

| Milestone | Status | Verdict | Notes |
|---|---|---|---|
| `M2.3` | **`VERIFIED_COMPLETE`** (local commit `71aa5e6`, 2026-12-06) | `PASS` | Grounded retrieval integrated into orchestrator by OpenCode Group 2; 5 files; snapshot-verified; NOT pushed |
| `M2.4.6` | **`VERIFIED_COMPLETE`** (local commit `d1a2364`, 2026-12-06) | `PASS` | Offline scientific validation benchmark (32/32 author-derived-label cases) committed by OpenCode Group 3; 2 files; snapshot-verified; NOT pushed; **expected labels are author-derived, NOT independently expert-adjudicated** |
| `M2.4.12` | `COMPLETED` (historical audit) | — | Baseline independent audit report recorded |
| `M2.4.13` | `COMPLETED` (historical design) | — | Remediation design recorded |
| `M2.4.14` | `COMPLETED` (historical impl) | — | Temperature affine policy & implementation report recorded |
| `M2.4.15` | `COMPLETED` (historical audit) | — | Independent audit surfacing 25 FS, 1 FPN, 7 FC, 32 FN, 2 crashes |
| `M2.4.16` | `COMPLETED` (approved design) | — | Remediation design approved for M2.4.17 execution |
| `M2.4.17` | **`VERIFIED_COMPLETE`** | **`PASS`** | Unified Scientific Validator Remediation across 7 authorized files; Gate 1 + independent Gate 2 `PASS` |
| `M2.4.18` | **`NOT_STARTED`** | `AWAITING_AUTHORIZATION` | Unseen independent holdout evaluation; reserved & unexposed |

---

## 2. M2.4.17 Verified Outcomes

- **Test Suites (`412 / 412` passed, `0` failed, `0` skipped):**
  - `python -m pytest tests/brain -q` -> `251 passed in 2.37s`
  - `python -m pytest tests/offline -q` -> `25 passed in 0.32s`
  - `python -m pytest projects/07-neo/tests -q` -> `136 passed in 3.04s`
- **Static Checks & CLI Determinism:**
  - `python -m mypy brain` -> `Success: no issues found in 34 source files`
  - `python -m ruff check` on all 7 authorized files -> `All checks passed!`
  - `python -m compileall -q brain` -> `rc=0`
  - `python -m brain.science.benchmark --format json` (x2) -> byte-identical (`58,108` bytes)
  - `python -m brain.science.benchmark --format markdown` (x2) -> byte-identical (`8,236` bytes)
- **Gate 1 & Gate 2 Independent Verdicts:**
  - Gate 1 (`GATE_RESULT.md`): `PASS` (historical verdict recorded at M2.4.17 time; report is external to this repository — recorded path in `EVIDENCE_INDEX.md` §4; existence/contents `UNKNOWN`, not re-verified)
  - Gate 2 Core Reviewer (`gate2_review_core.md`): `PASS`
  - Gate 2 Verifier & Tests Reviewer (`gate2_review_verifier_tests.md`): `PASS`
  - Gate 2 Challenger (`challenger_eval/`): `PASS` (Phase 1 offline audit + Phase 2 isolated performance)
- **Security & Invariants:**
  - `SEC-01` through `SEC-08`: **`8 / 8` PASS** with outbound `socket.socket` and `socket.create_connection` blocked (`RuntimeError`)
  - `ClaimKind` total matrix (`60/60`) & boundary `ValidationError` probes (`12/12`): `PASS`
  - Challenger empirical boundary probes (`20/20` + `13/13`): `PASS`
  - NLI remains strictly veto-only; provenance, privacy, citation, and project-isolation invariants preserved.
- **M2.4.15 Blind Regression (`160` cases / `213` author-locked claims, sockets blocked):**
  - `ScientificValidator`: **`209 / 213` (`98.12%`)** exact claim match; **`159 / 160` (`99.38%`)** case-level abstention accuracy.
  - `EvidenceSupportVerifier`: `208 / 213` (`97.65%`) exact claim match.
  - False Support (`FS`): **`0`** (`25/25` eliminated)
  - False Partial on Negative (`FPN`): **`0`** (`1/1` `H15-TAX-04a` eliminated)
  - False Contradiction (`FC`): **`0`** (`7/7` eliminated)
  - Runtime Crashes: **`0`** (`2/2` `H15-PRV-06`, `H15-PRV-08` eliminated)
  - **3 Conservative False Negatives:** `H15-POS-07a` (`ATTR:reach` argument mismatch), `H15-REL-02b` (`REL:recruit` vs `REL:bind`), `H15-PRV-10a` (`REL:eliminat` vs `ATTR:decrease`)
  - **1 Intentional §3.4 Role-Swap Abstention:** `H15-CAU-03a` (`CAUSES` role swap abstains as `insufficient_evidence` rather than `contradicted` to preserve `tests/brain/test_validation.py`)
- **Historical Replays (Fixtures & Expected Labels Unmodified):**
  - `M2.4.6`: `32/32` raw and policy-adjusted
  - `M2.4.8`: `30/34` raw, `32/34` M2.4.14-policy, `34/34` M2.4.17-policy (`0` FS/FPN/FC)
  - `M2.4.9`: `61/64` raw, `62/64` M2.4.14-policy, `64/64` M2.4.17-policy (`0` FS/FPN/FC)
  - `M2.4.10`: `134/134`
  - Temperature Normalization + `0.1 C` C-rate probes: `8/8`
  - `M2.4.12` (`102` cases): `82/102` (`EvidenceSupportVerifier`, `FS=0, FPN=0, FC=0, FN=11`), `78/102` (`GroundedRetriever` + `ScientificValidator`, `FS=0, FPN=0, FC=0, FN=11`; 4 diffs `BLIND-PRV-02/03/04/08` due to retriever excluding restricted/blank-provenance docs).
- **Performance (`160` M2.4.15 cases / `213` claims, isolated single-process):**
  - Cold (`cache_clear()`): median `1.9790 ms` (`<= 10.0 ms`), mean `2.2686 ms`, p95 `4.0034 ms`, p99 `4.8892 ms`, peak `tracemalloc` `5.5088 MB` (`<= 6.0 MB`), throughput `437.7 cases/s`
  - Warm (`5` sweeps, `800` evals): median `0.2372 ms` (`<= 2.0 ms`), mean `0.2784 ms`, p95 `0.5790 ms`, p99 `0.8302 ms`, `2095` cache hits / `0` misses, throughput `3557.4 cases/s`
  - Warm vs cold `model_dump(mode="json")`: `160/160` byte-identical.

---

## 3. Authorized Modified Files & Protected Working Tree

Only these 7 repository files were modified by M2.4.17 and committed in `e4574353f6d9221dc201359a7fb52c90ef09faf5` (parent `bc24c99de8005eed74a9d116349fce483d012509`; `git diff HEAD` empty across all 7 files; working-tree and `git cat-file blob HEAD:<file>` SHA-256 hashes match identically; not pushed):

1. `brain/science/ir.py` — `26ddefaa4f7323753f6b90df8981784398afda72633ad84972116eeb150f596e`
2. `brain/science/measurements.py` — `0dba7c67d9a79f779c8900cefbb00c9124ba9878035ac4f58df2aef6431c37c1`
3. `brain/science/decompose.py` — `5aaca6604e81a083bc2580465b49449c48b3d10eda3619c9881f99692fedb523`
4. `brain/science/alignment.py` — `ee5ab607690cb3bddf791b64dbf7e095107fd92ecb3e518cf720b8d3361ae214`
5. `brain/science/verifier.py` — `e12d22dd05ff793ca7d2a0ce5f8fe103c7835057a970da07397f8f63c6ed62d2`
6. `brain/science/validator.py` — `629997e999e4bf30bf12bcba10ae42c0397ce22d4765702a9c6123d3d42ab18e`
7. `tests/brain/test_validation.py` — `f5b36da616926214f93effe18f0edeb6d6021e9e3373f27c39a190df5096af16`

Pre-existing unrelated tracked modifications (`M brain/core/orchestrator.py`, `M brain/knowledge/__init__.py`, `M brain/science/__init__.py`, `M tests/brain/test_prototype.py`) and all pre-existing untracked files were preserved untouched **at M2.4.17 time**; those four tracked modifications were subsequently committed by OpenCode Groups 1–2 (`713bd7b` committed `brain/science/__init__.py` as part of the repair set; `71aa5e6` committed `brain/core/orchestrator.py`, `brain/knowledge/__init__.py`, `tests/brain/test_prototype.py` as part of M2.3). All 10 untracked scratch files remain untouched.

---

## 4. Cross-IDE Instruction File Status

Checked in `E:\CORTEXX-TRANSFORMERS` on `2026-12-06T19:40:16+05:30`:
- `AGENTS.md`: does not exist
- `GEMINI.md`: does not exist
- `CLAUDE.md`: does not exist
- `.clinerules` / `.clinerules.md`: do not exist
- `opencode.json` / `OPENCODE.md` / `.opencode/`: do not exist

Per policy ("only if those files already exist and can be safely updated"), **none** were created or modified. Cross-IDE sequential handover rules are stored in `PROJECT_MEMORY/HANDOVER.md` and `PROJECT_MEMORY/AGENT_STATE.json`.

---

## 5. Ground-Truth & `UNKNOWN` / Unverified Facts

- **Ground-Truth Limitation:** All evaluated scientific benchmark datasets (`M2.4.6`, `M2.4.8`, `M2.4.9`, `M2.4.10`, `M2.4.12`, `M2.4.15`) rely on author-derived locked expected labels for deterministic policy regression, **not** independently expert-adjudicated ground truth. Benchmark accuracy does not prove general scientific truth.
- **Antigravity Numeric Quota:** Exact remaining quota percentage and reset window are **`UNKNOWN`** (not exposed via non-intrusive config; only HTTP `429 RESOURCE_EXHAUSTED` timestamps and `config.json` `useAiCredits: true` were observed).
- **M2.4.18 Unseen Holdout:** Contents, case count, and performance on the unseen holdout are **`UNKNOWN`** (deliberately unexposed and reserved for M2.4.18).
- **Pre-M2.4.12 History:** Exact commit/report details for `M2.4.6`–`M2.4.11` beyond the replay scripts evaluated during M2.4.17 are **`UNKNOWN`** in this session's local evidence.

---

## 6. OpenCode Groups 1–3 Local Commits (2026-12-06) — Verified, NOT Pushed

Three staged commits executed by OpenCode under explicit user authorization, each verified against a clean `git archive HEAD` snapshot. Full evidence: `PROJECT_MEMORY/EVIDENCE_INDEX.md` §5. Nothing was pushed (branch has no upstream; `git ls-remote --heads origin feat/scientific-data-pipeline-sprint-2` returned empty).

| Group | Commit | Message | Files |
|---|---|---|---|
| 1 — HEAD repair | `713bd7baf18049ef5f79ec54b2feab878101b31c` | `feat(brain): add claim contracts and evidence index (repair HEAD imports)` | `brain/science/claims.py`, `brain/knowledge/index.py`, `brain/science/__init__.py` |
| 2 — M2.3 retrieval | `71aa5e6a68ea393d2af4ec42d6d2abefc2d70fed` | `feat(brain): integrate grounded retrieval into orchestrator (M2.3)` | `brain/knowledge/retriever.py`, `brain/knowledge/__init__.py`, `brain/core/orchestrator.py`, `tests/brain/test_retrieval.py`, `tests/brain/test_prototype.py` |
| 3 — M2.4.6 benchmark | `d1a2364924bd377a9ba57c7544da3ba6013f2e92` | `feat(brain): add offline scientific validation benchmark (M2.4.6)` | `brain/science/benchmark.py`, `tests/brain/test_scientific_benchmark.py` |

**Group 1 rationale:** the committed tree at `8ddf824` was not self-contained — `brain/science/verifier.py` and related modules imported untracked `brain/science/claims.py` and `brain/knowledge/index.py` (HEAD breakage reproduced before the fix). Snapshot post-commit: `brain.science.verifier` / `brain.science.validator` imports OK.

**Group 2 verification:** `tests/brain/test_retrieval.py` 29 passed; `tests/brain/test_prototype.py` 77 passed (75 → 77, +2 retrieval-related tests); working-tree `tests/brain` 251 passed; `tests/offline` 25 passed; `mypy brain` 0 issues (34 files); `compileall` rc=0; clean-snapshot `tests/brain` 236 collected / 236 passed + `tests/offline` 25 passed; 5 module imports OK including `brain.knowledge.retriever` (`GroundedRetriever` ImportError resolved).
- **Ruff waiver (Group 2, user-authorized Option 1):** `ruff check` reported 42 findings, all proven **pre-existing at HEAD** and outside the change's semantic diff (orchestrator `BLE001` at unchanged HEAD line 121; `test_prototype.py` 41/41 findings unchanged — Group 2 edits only at lines 1244–1288). Waiver recorded as a **pre-existing lint baseline exception**; no lint cleanup was authorized or performed. `ruff check` on the two Group 3 files passed cleanly (`All checks passed!`).

**Group 3 verification:** `tests/brain/test_scientific_benchmark.py` 15 passed; `tests/brain` 251 passed; `tests/offline` 25 passed; `mypy brain` 0 issues; `ruff check` on both files `All checks passed!`; `compileall` rc=0. Benchmark: **32/32 cases, 38/38 claims, case accuracy 1.0, FS=0, FC=0, discrepancies=0, 20 correct / 0 incorrect abstentions** across all 8 categories A–H. CLI determinism byte-identical across two runs in both working tree and clean snapshot: JSON `c1e9df1e54dddc061ac2454a8ae11d170c117c010b5d35ef9928ba56412d2c20` (58,108 bytes), Markdown `b406e34cd8e78353f4fd9cfb30c05c8ad4a2a2f37f5bea91fd784e4c8073ffc0` (8,236 bytes). Clean snapshot: 4 module imports OK, 251 tests collected (0 errors) / 251 passed, offline 25 passed → no hidden untracked-file dependency.

**Clean-snapshot (Group 3, `git archive HEAD`):** collection 251 tests 0 errors → 251 passed; offline 25 passed; snapshot CLI hashes identical to working-tree hashes (cross-environment determinism).

**⚠ Ground-truth limitation (preserved):** all expected labels in the M2.4.6 benchmark (and M2.4.8–M2.4.15 datasets) are **author-derived locked regression labels, not independently expert-adjudicated ground truth**. The 32/32 result demonstrates deterministic policy conformance of `ScientificValidator` / `EvidenceSupportVerifier` to author-defined expectations — it is **not** independent scientific validation, expert-confirmed ground truth, or proof of general scientific correctness.

**Post-commit state:** staging empty; exactly 10 untracked scratch files preserved byte-for-byte (audit completed, inspection only — see final delivery report); no amend/push/reset/restore/clean/branch switch; no source or test files modified outside the three commit sets.
