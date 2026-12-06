# CORTEXX-TRANSFORMERS — Evidence Index

## 1. Repository & Git Verification (Current)

- **Repository Root:** `E:\CORTEXX-TRANSFORMERS` (`git rev-parse --show-toplevel` -> `E:/CORTEXX-TRANSFORMERS`)
- **Branch:** `feat/scientific-data-pipeline-sprint-2`
- **Current Commit HEAD (2026-12-06, OpenCode Group 3):** `d1a2364924bd377a9ba57c7544da3ba6013f2e92` (`d1a2364`, parent `71aa5e6a68ea393d2af4ec42d6d2abefc2d70fed`, message: `feat(brain): add offline scientific validation benchmark (M2.4.6)`, push NOT performed)
- **Local Commit Chain (newest first, all verified ancestors of HEAD, none pushed):** `d1a2364` (Group 3 — M2.4.6 benchmark) → `71aa5e6` (Group 2 — M2.3 retrieval) → `713bd7b` (Group 1 — HEAD dependency repair) → `8ddf824` (persistent project memory graph) → `e457435` (M2.4.17)
- **M2.4.17 Commit (historical):** `e4574353f6d9221dc201359a7fb52c90ef09faf5` (`e457435`); **Parent Commit (`HEAD^` at that time):** `bc24c99de8005eed74a9d116349fce483d012509`
- **M2.4.17 Commit Message:** `feat(brain): complete M2.4.17 scientific validator remediation` (`7 files changed, 10543 insertions(+)`; push NOT performed)
- **Git Blob Consistency:** `git diff HEAD` across all 7 M2.4.17 files is empty (`''`) and `git cat-file blob HEAD:<file>` SHA-256 hashes match Final Verified SHA-256 (`7/7`).
- **Pre-existing Unrelated Tracked Modifications at M2.4.17 Time (historical — subsequently committed by OpenCode Groups 1–2):**
  - `M brain/core/orchestrator.py` → committed in Group 2 `71aa5e6`
  - `M brain/knowledge/__init__.py` → committed in Group 2 `71aa5e6`
  - `M brain/science/__init__.py` → committed in Group 1 `713bd7b`
  - `M tests/brain/test_prototype.py` → committed in Group 2 `71aa5e6`
- The five Memory Graph documents were committed in `8fb14cb`.
- Commit message: `docs: reconcile project memory after M2.3 and M2.4.6`.
- Commit is local and has not been pushed.
- The three subsequent documentation corrections (`PROJECT_STATE.md`, `HANDOVER.md`, `AGENT_STATE.json`) were later committed together with this F1 correction in `ccdf07d640707ae2c298f584ab3e712ef4895cc5` (`docs: finalize memory graph post-commit corrections`); 10 untracked scratch files remain preserved untouched.

## 2. M2.4.17 File SHA-256 Hash Manifest

| File | Pre-M2.4.17 Backup SHA-256 | Resumed Gate 0 Backup SHA-256 | Final Verified SHA-256 |
|---|---|---|---|
| `brain/science/ir.py` | `96bcb32c40c01ba1de0f07b3ff1c876a70b6ee15f981cd15ea8e09bb96d2446d` | `1bbb9a02fc0dfaf7ec16dc14f87f1f6dea712ad3da32a4957880f5c07b69fda7` | `26ddefaa4f7323753f6b90df8981784398afda72633ad84972116eeb150f596e` |
| `brain/science/measurements.py` | `0d9776ea8b7f3bfa002fe9caa3c393a1b2439194c48147a5a9c36cb05e3cae15` | `18bc8dd401b66d3afb092349e14b788abf3dcbe67d8e897f3ef30aebd1b4c127` | `0dba7c67d9a79f779c8900cefbb00c9124ba9878035ac4f58df2aef6431c37c1` |
| `brain/science/decompose.py` | `830cb577aa9fba7f1afb1934bc37a779b70c232589278bc4487d20177cbad13a` | `7970cfac3253152c247bf826544dda732aadd60e6f1906e8da7e62429337c7d1` | `5aaca6604e81a083bc2580465b49449c48b3d10eda3619c9881f99692fedb523` |
| `brain/science/alignment.py` | `d010a4adb6226867bdf1ddc808131d6513807e846a6cf064edf9f377c7672706` | `d010a4adb6226867bdf1ddc808131d6513807e846a6cf064edf9f377c7672706` | `ee5ab607690cb3bddf791b64dbf7e095107fd92ecb3e518cf720b8d3361ae214` |
| `brain/science/verifier.py` | `1b6d59a1b244747343edb953dc8de11b787f4a986ef25bcfe9ba5c9ed040a057` | `cadff77e763d33d33024b05050ca47025da54be1ba223776221915507ab8ddc9` | `e12d22dd05ff793ca7d2a0ce5f8fe103c7835057a970da07397f8f63c6ed62d2` |
| `brain/science/validator.py` | `164acb89034b603927d7f143b9b5744253a4ed3d69072628bbae2f558a6af774` | `164acb89034b603927d7f143b9b5744253a4ed3d69072628bbae2f558a6af774` | `629997e999e4bf30bf12bcba10ae42c0397ce22d4765702a9c6123d3d42ab18e` |
| `tests/brain/test_validation.py` | `86ba6efae057e352f1ce48fdeadf623f9fa6339e9f078bec4cc77c48ab287ab8` | `86ba6efae057e352f1ce48fdeadf623f9fa6339e9f078bec4cc77c48ab287ab8` | `f5b36da616926214f93effe18f0edeb6d6021e9e3373f27c39a190df5096af16` |

Protected Untouched Contracts:
- `brain/science/claims.py`: `e4db054a22f2ec42c62df9ec2eb7d043f68e503977dc0082db64ccb1f38bb7ef`
- `brain/models/result.py`: `a4b80db33b7ef00a51c8fb0c0be560a41496d4afafd0ade1f150d202533011f8`
- `brain/science/benchmark.py`: `ec6966520973f0a4ee74f2718ff7ead0cc7ebbf0db4fed27bf00115894a2efd2`

## 3. Executed Verification Commands & Results (`GATE_RESULT.md` — narrative report external to this repository; availability `UNKNOWN`, see §4)

| Check | Exact Command | Exit Code | Result |
|---|---|---|---|
| Brain tests | `python -m pytest tests/brain -q` | `0` | `251 passed in 2.37s` (`0` failed, `0` skipped) |
| Offline tests | `python -m pytest tests/offline -q` | `0` | `25 passed in 0.32s` (`0` failed, `0` skipped) |
| Neo tests | `python -m pytest projects/07-neo/tests -q` | `0` | `136 passed in 3.04s` (`0` failed, `0` skipped) |
| Mypy | `python -m mypy brain` | `0` | `Success: no issues found in 34 source files` |
| Ruff | `python -m ruff check brain/science/ir.py brain/science/measurements.py brain/science/decompose.py brain/science/alignment.py brain/science/verifier.py brain/science/validator.py tests/brain/test_validation.py` | `0` | `All checks passed!` |
| Bytecode compile | `python -m compileall -q brain` | `0` | Clean |
| CLI determinism (JSON x2) | `python -m brain.science.benchmark --format json` | `0` / `0` | Byte-identical `58,108` bytes (`c1e9df1e54dddc061ac2454a8ae11d170c117c010b5d35ef9928ba56412d2c20`) |
| CLI determinism (MD x2) | `python -m brain.science.benchmark --format markdown` | `0` / `0` | Byte-identical `8,236` bytes (`b406e34cd8e78353f4fd9cfb30c05c8ad4a2a2f37f5bea91fd784e4c8073ffc0`) |

## 4. External Reports, Audits & Backups

> **Evidence reconciliation (2026-12-06, findings F-A/F-B):** `M2.4.17_IMPLEMENTATION_REPORT.md` and `GATE_RESULT.md` are narrative reports recorded below at paths **external to this repository**. Their existence at those recorded paths and their contents are **`UNKNOWN`** — not verified: external locations are outside the authorized search scope of the reconciliation task (no external access performed), and neither file was ever committed to git (verified via `git rev-list --all --objects`, no match). **Independently verifiable evidence** for M2.4.17 does not depend on these reports: it is the git/blob SHA-256 manifest in §2 and the exact commands/exit codes/results in §3.

- **M2.4.17 Final Implementation Report:** `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\M2.4.17_IMPLEMENTATION_REPORT.md`
- **M2.4.17 Final Integrity Manifest:** `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\m2417_final_integrity_manifest.json`
- **Gate 1 Result:** `C:\Users\fix\.gemini\antigravity\scratch\teamwork\ecb778da-33b0-462e-8be9-3e3866dd0d21\.agents\teamwork\teamwork_orchestrator_1_gen3\GATE_RESULT.md`
- **Gate 2 Independent Reviews:**
  - `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\gate2_review_core.md`
  - `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\gate2_review_verifier_tests.md`
- **Gate 2 Challenger Audit Outputs:**
  - `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\challenger_eval\m2415_blind_audit.json`
  - `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\challenger_eval\historical_replays.json`
  - `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\challenger_eval\security_and_boundary_probes.json`
  - `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\challenger_eval\extra_boundary_probes.json`
  - `C:\Users\fix\.gemini\antigravity\brain\be77cad3-35bf-4e06-80c2-7b18504a36f0\m2417_artifacts\challenger_eval\performance_results.json`
- **Backups:**
  - Pre-M2.4.17 backup: `C:\Users\fix\.gemini\antigravity\brain\ab4bd8f4-67ba-4820-ac45-c4b7bfa3d878\scratch\m2417_backup_20261205_195500`
  - Resumed Gate 0 backup: `C:\Users\fix\.gemini\antigravity\brain\fb723a42-1a89-4603-9ffd-3907e776b2dd\m2417_artifacts\pre_edit_backup`
  - Host plugin hook backup: `C:\Users\fix\.gemini\backups\endor-labs-agent-kit-20261206T074900`
- **Historical M2.4.12–M2.4.16 Artifacts:**
  - `C:\Users\fix\.gemini\antigravity\brain\ab4bd8f4-67ba-4820-ac45-c4b7bfa3d878\scratch\m2412_audit_20261205_185600\M2.4.12_INDEPENDENT_AUDIT_REPORT.md`
  - `C:\Users\fix\.gemini\antigravity\brain\ab4bd8f4-67ba-4820-ac45-c4b7bfa3d878\scratch\m2413_design_20261205_191200\M2.4.13_REMEDIATION_DESIGN.md`
  - `C:\Users\fix\.gemini\antigravity\brain\ab4bd8f4-67ba-4820-ac45-c4b7bfa3d878\scratch\m2414_artifacts_20261205_191700\M2.4.14_IMPLEMENTATION_REPORT.md`
  - `C:\Users\fix\.gemini\antigravity\brain\ab4bd8f4-67ba-4820-ac45-c4b7bfa3d878\scratch\m2415_independent_audit_20261205_193900\M2.4.15_INDEPENDENT_AUDIT_REPORT.md`
  - `C:\Users\fix\.gemini\antigravity\brain\ab4bd8f4-67ba-4820-ac45-c4b7bfa3d878\scratch\m2416_remediation_design_20261205_194900\M2.4.16_REMEDIATION_DESIGN.md`

## 5. OpenCode Group 1–3 Commits — Evidence (2026-12-06, Local, NOT Pushed)

**Verification context:** repository `E:/CORTEXX-TRANSFORMERS`, branch `feat/scientific-data-pipeline-sprint-2`, HEAD `d1a2364924bd377a9ba57c7544da3ba6013f2e92`. Preflight before each commit: root/branch/HEAD match, staging empty, prior commits verified as ancestors. Post-commit: staging empty, no unrelated tracked file modified, 10 untracked scratch files byte-for-byte untouched. **No push** (branch has no upstream; `git ls-remote --heads origin feat/scientific-data-pipeline-sprint-2` returned empty). No amend/reset/restore/clean/branch switch performed.

### Group 1 — HEAD Dependency Repair `713bd7baf18049ef5f79ec54b2feab878101b31c`

- **Message:** `feat(brain): add claim contracts and evidence index (repair HEAD imports)` · **3 files changed** (parent `8ddf8247530168e8df8d0f57b90994af977cb183`)
- **Why:** the committed tree at `8ddf824` was not self-contained — `brain/science/verifier.py` and related modules imported untracked `brain/science/claims.py` and `brain/knowledge/index.py` (HEAD breakage reproduced before the fix; fixed after).
- **Committed file SHA-256 (git blob):**
  | File | SHA-256 |
  |---|---|
  | `brain/science/claims.py` | `e4db054a22f2ec42c62df9ec2eb7d043f68e503977dc0082db64ccb1f38bb7ef` |
  | `brain/knowledge/index.py` | `59a320c1a1c1b17cc21926a1ae9cf6b41ce0a287a092d896bb302775fffde0fa` |
  | `brain/science/__init__.py` | `ec0cb9a6104836226842a32cc026e862b5e6fc609bf8434634f73170b83133aa` |
- **Archive verification:** clean `git archive HEAD` snapshot — `brain.science.verifier` and `brain.science.validator` imports OK (repaired).

### Group 2 — M2.3 Retrieval Integration `71aa5e6a68ea393d2af4ec42d6d2abefc2d70fed`

- **Message:** `feat(brain): integrate grounded retrieval into orchestrator (M2.3)` · **5 files changed, 29+2 tests added** (parent `713bd7baf18049ef5f79ec54b2feab878101b31c`)
- **Committed file SHA-256 (git blob):**
  | File | SHA-256 |
  |---|---|
  | `brain/knowledge/retriever.py` | `f02855d9575a1f952de135a264b5357c719fd66eca37598b79e9eead0776d47c` |
  | `brain/knowledge/__init__.py` | `4456148d7b8acf3f0a52638162850fff2ad58a00ce075b9edcfa07c692fbcff9` |
  | `brain/core/orchestrator.py` | `cc6793e19fdc996c6a4c827803c4f1b0e53cd3aab7946321375c568b1175b614` |
  | `tests/brain/test_retrieval.py` | `f1ff0d13be65103e4f2d07f1196bffb670b5f657388b347914aa92d6ff17e300` |
  | `tests/brain/test_prototype.py` | `0780c7f9eb3adabeb9427a37d4652e6faf080c01629e10c0e5c0404f69c5af51` |
- **Test evidence (working tree):** `tests/brain/test_retrieval.py` → `29 passed`; `tests/brain/test_prototype.py` → `77 passed` (75 → 77, +2 retrieval-related); `tests/brain -q` → `251 passed`; `tests/offline -q` → `25 passed`.
- **Static checks:** `python -m mypy brain` → `Success: no issues found in 34 source files`; `python -m compileall -q brain tests/brain` → `rc=0`.
- **Ruff — user-authorized pre-existing-baseline waiver (Option 1):** `ruff check` on the 5 Group 2 files reported 42 findings, all proven **pre-existing at HEAD and outside the change's semantic diff** (orchestrator `BLE001` at unchanged HEAD line 121; `test_prototype.py` 41/41 findings unchanged — Group 2 edits only at lines 1244–1288). Waiver recorded as a pre-existing lint baseline exception; **no lint cleanup performed** (not authorized).
- **Archive verification (`git archive HEAD` snapshot):** 5 module imports OK (incl. `brain.knowledge.retriever` — `GroundedRetriever` ImportError resolved); collection `236 tests / 0 errors` → `236 passed`; `tests/offline` → `25 passed`. Snapshot is self-contained (tracked files only).

### Group 3 — M2.4.6 Scientific Benchmark `d1a2364924bd377a9ba57c7544da3ba6013f2e92`

- **Message:** `feat(brain): add offline scientific validation benchmark (M2.4.6)` · **2 files, 3449 insertions** (parent `71aa5e6a68ea393d2af4ec42d6d2abefc2d70fed`)
- **Committed file SHA-256 (git blob == working tree == §2 protected-contract hash for `benchmark.py`):**
  | File | SHA-256 |
  |---|---|
  | `brain/science/benchmark.py` | `ec6966520973f0a4ee74f2718ff7ead0cc7ebbf0db4fed27bf00115894a2efd2` |
  | `tests/brain/test_scientific_benchmark.py` | `9c57d270fb9d16745b89d055667e2d9d376b449cdb86d8e46f137f0f5328f89c` |
- **Test evidence:** `tests/brain/test_scientific_benchmark.py -q` → `15 passed`; `tests/brain -q` → `251 passed`; `tests/offline -q` → `25 passed`.
- **Static checks:** `python -m mypy brain` → `Success: no issues found in 34 source files`; `python -m ruff check brain/science/benchmark.py tests/brain/test_scientific_benchmark.py` → `All checks passed!`; `python -m compileall -q brain tests/brain` → `rc=0`.
- **Benchmark results (all categories A–H):** `32/32` cases (`case_accuracy 1.0`), `38/38` claims (`claim_accuracy 1.0`), false supports `0`, false contradictions `0`, discrepancies `0`, correct abstentions `20` / incorrect `0`, confusion-matrix total `38`. Per-category: direct_support 2/2, unsupported_claims 3/3, contradictions 3/3, insufficient_evidence 3/3, quantity_validation 7/7, claim_kind_integrity 2/2, provenance_and_privacy 6/6, adversarial_lexical 6/6 — all `FS=0 FC=0`.
- **Benchmark reproducibility (byte-identical SHA-256, two runs each, working tree AND clean snapshot):**
  | Format | SHA-256 | Bytes | Runs |
  |---|---|---|---|
  | JSON | `c1e9df1e54dddc061ac2454a8ae11d170c117c010b5d35ef9928ba56412d2c20` | `58,108` | 2/2 identical |
  | Markdown | `b406e34cd8e78353f4fd9cfb30c05c8ad4a2a2f37f5bea91fd784e4c8073ffc0` | `8,236` | 2/2 identical |
  Snapshot hashes equal working-tree hashes (cross-environment determinism).
- **Archive verification (`git archive HEAD` snapshot):** `brain.science.benchmark`, `brain.science.verifier`, `brain.science.validator`, `brain.knowledge.retriever` imports OK; collection `251 tests / 0 errors` → `251 passed`; `tests/offline` → `25 passed` → no hidden dependency on untracked files.

### ⚠ Scientific Ground-Truth Limitation (applies to Section 5 benchmark evidence)

All expected labels used by the M2.4.6 benchmark (and the M2.4.8–M2.4.15 datasets) are **author-derived locked regression labels, not independently expert-adjudicated ground truth**. The `32/32` result demonstrates deterministic policy conformance of `ScientificValidator` / `EvidenceSupportVerifier` to author-defined expectations only. It is **not** independent scientific validation, expert-confirmed ground truth, or proof of general scientific correctness.
