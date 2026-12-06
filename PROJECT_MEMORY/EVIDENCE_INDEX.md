# CORTEXX-TRANSFORMERS — Evidence Index

## 1. Repository & Git Verification (Current)

- **Repository Root:** `E:\CORTEXX-TRANSFORMERS` (`git rev-parse --show-toplevel` -> `E:/CORTEXX-TRANSFORMERS`)
- **Branch:** `feat/scientific-data-pipeline-sprint-2`
- **M2.4.17 Commit HEAD:** `e4574353f6d9221dc201359a7fb52c90ef09faf5` (`e457435`)
- **Parent Commit (`HEAD^`):** `bc24c99de8005eed74a9d116349fce483d012509`
- **Commit Message:** `feat(brain): complete M2.4.17 scientific validator remediation` (`7 files changed, 10543 insertions(+)`; push NOT performed)
- **Git Blob Consistency:** `git diff HEAD` across all 7 M2.4.17 files is empty (`''`) and `git cat-file blob HEAD:<file>` SHA-256 hashes match Final Verified SHA-256 (`7/7`).
- **Pre-existing Unrelated Tracked Modifications Preserved Unstaged:**
  - `M brain/core/orchestrator.py`
  - `M brain/knowledge/__init__.py`
  - `M brain/science/__init__.py`
  - `M tests/brain/test_prototype.py`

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

## 3. Executed Verification Commands & Results (`GATE_RESULT.md`)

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
