# CORTEXX-TRANSFORMERS — Resource & Quota Ledger

## 1. Antigravity Quota Visibility

- **Numeric Remaining Quota / Reset Window:** **`UNKNOWN`** (no programmatic quota-percentage or reset-timestamp readout was executed or exposed without starting an unprompted swarm status check; numbers are never invented).
- **Host Config (`C:\Users\fix\.gemini\config\config.json`):** `"useAiCredits": true`, `"permissionPreset": "AGENT_PERMISSION_PRESET_TURBO"`.

## 2. Observed HTTP 429 (`RESOURCE_EXHAUSTED`) Incidents

During M2.4.17 Teamwork execution (`ecb778da-33b0-462e-8be9-3e3866dd0d21`):

1. **Incident Window 1 (Gen 1 Orchestrator `fb723a42`):**
   - Repeated `RESOURCE_EXHAUSTED (code 429): Resource has been exhausted (e.g. check quota)` notifications observed from `2026-12-06T03:29:40Z` through `2026-12-06T06:59:03Z` after Wave 1 (`ir.py`, `measurements.py`, `verifier.py`, `validator.py`) and Wave 2A (`decompose.py`).
   - **Recovery:** Teamwork Lead respawned Gen 2 orchestrator (`ef1fdf7e`) at `2026-12-06T07:08:04Z` preserving Gate 0 backups and Wave 1/2A edits.
2. **Incident Window 2 (Gen 2 Orchestrator `ef1fdf7e`) & Server Restart:**
   - Repeated `RESOURCE_EXHAUSTED (code 429)` notifications observed from `2026-12-06T08:04:06Z` through `2026-12-06T09:09:45Z` immediately after Test Writer M4 (`47e755d8`) updated `tests/brain/test_validation.py`.
   - Host server restart notice observed at `2026-12-06T13:38:34Z` (stopped background tasks).
   - **Recovery:** Resumed on user `continue working` command; Teamwork Lead spawned Gen 3 orchestrator (`be77cad3`) at `2026-12-06T13:40:27Z`, which completed all Challenger repairs, Gate 1 (`GATE_RESULT.md`), Gate 2 independent reviews, and `M2.4.17_IMPLEMENTATION_REPORT.md`. (F-B: both narrative reports are external to this repository — recorded paths in `EVIDENCE_INDEX.md` §4; existence at those paths and contents `UNKNOWN`, not re-verified.)

## 3. Host Environment Resource Notes

- **Python Interpreter:** `C:\Users\fix\AppData\Local\Programs\Python\Python311\python.EXE` (`3.11.9`). Microsoft Store `WindowsApps\python3.EXE` (`size=0`) is a stub and must not be used.
- **Plugin Hook Configuration:** `C:\Users\fix\.gemini\config\plugins\endor-labs-agent-kit\hooks.json` repaired to invoke native Python 3.11 scripts directly (backup at `C:\Users\fix\.gemini\backups\endor-labs-agent-kit-20261206T074900`).
- **WSL State:** Only `docker-desktop` is registered under `HKCU\Software\Microsoft\Windows\CurrentVersion\Lxss` (no `/bin/bash` distro).
- **Performance Headroom (M2.4.17):** Cold median `1.9790 ms` (vs `10.0 ms` budget), cold peak `tracemalloc` `5.5088 MB` (vs `6.0 MB` budget), warm median `0.2372 ms` (vs `2.0 ms` budget).
