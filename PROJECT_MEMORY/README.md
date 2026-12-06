# CORTEXX Persistent Project Memory (`PROJECT_MEMORY`)

## 1. Memory Contract

This directory is the canonical, repository-local state and handover record for **CORTEXX-TRANSFORMERS**:

- **Canonical Repository Root:** `E:\CORTEXX-TRANSFORMERS`
- **Sibling Repository Exclusion:** Never confuse this repository with `E:\CORTEXX-TRANSFORMER`. All paths, hashes, Git checks, and milestone statuses here apply strictly to `E:\CORTEXX-TRANSFORMERS`.
- **Target Branch / M2.4.17 Commit HEAD:** `feat/scientific-data-pipeline-sprint-2` / `e4574353f6d9221dc201359a7fb52c90ef09faf5` (parent pre-M2.4.17 HEAD: `bc24c99de8005eed74a9d116349fce483d012509`).

## 2. File Map

| File | Purpose | Mutability |
|---|---|---|
| `README.md` | Memory contract, boundaries, and update protocol | Update only on protocol changes |
| `PROJECT_STATE.md` | Verified current state, test/audit status, and `UNKNOWN` items | Overwrite with verified state after completed gates |
| `TASK_GRAPH.json` | Structured milestones, dependencies, owners, statuses, and evidence | Update upon verified milestone transitions |
| `DECISIONS.md` | Architectural, security, governance, and host decisions | **Append-only** |
| `EVIDENCE_INDEX.md` | Exact commands, outputs, SHA-256 hashes, backups, and external report paths | Append/update with verified evidence only |
| `AGENT_STATE.json` | Sequential IDE state, active leases, and file ownership records | Update at IDE start and handover |
| `RESOURCE_LEDGER.md` | Observed quota visibility, HTTP 429 incidents, and host resource notes | Append/update with observed facts only |
| `HANDOVER.md` | Exact next action and strict sequential IDE handover checklist | Update at each handover boundary |
| `HISTORY/` | Immutable milestone snapshots | **Write-once / immutable** |

## 3. Update & Integrity Protocol

1. **Evidence Before Completion:** Never mark any milestone `VERIFIED_COMPLETE` or `PASS` without recorded command outputs, exit codes, and post-edit SHA-256 hashes.
2. **Never Fabricate Unknowns:** If quota numbers, historical origins, or runtime metrics are not directly observed in tool output or verified files, record them explicitly as `UNKNOWN`.
3. **Ground-Truth Disclosure:** Distinguish author-derived locked regression labels (`M2.4.6`–`M2.4.15`) from independently expert-adjudicated scientific ground truth. Never claim benchmark accuracy proves scientific truth.
4. **Strict Sequential IDE Order:**
   1. **Antigravity** completes and hands over (`AGENT_STATE.json` lease released).
   2. **OpenCode** starts only after Antigravity handover is recorded.
   3. **Cline** starts only after OpenCode handover is recorded.
   - **Never run Antigravity, OpenCode, and Cline in parallel** on `E:\CORTEXX-TRANSFORMERS`.
5. **Pre-Edit Safety:** Every future IDE session must read `PROJECT_STATE.md`, `HANDOVER.md`, `AGENT_STATE.json`, and `TASK_GRAPH.json` before taking action, verify `git rev-parse --show-toplevel`, branch, HEAD, and `git status --short`, and preserve all pre-existing modified and untracked files unless explicitly authorized.
