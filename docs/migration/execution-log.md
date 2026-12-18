# DPO4Desk GUI migration execution log

## 2026-12-18 — backend boundary and first composed GUI slice

- **Run ID:** 2026-12-18-gui-foundation-01
- **Date/time UTC:** 2026-12-18T04:15:09Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch and starting HEAD:** `feature/extract-gui-from-driver`,
  `030d900b95364ad12def3b63b9d6c317055d79ac`
- **Phase:** Stage 0 boundary foundation; Stage 1 initial shell; Stage 2
  connection slice
- **Status:** PARTIAL — implementation gates below pass locally; hosted CI,
  packaging and the remaining feature slices are open.

### Changes

- `docs/migration/decisions/0001-gui-extraction-boundaries.md` — recorded
  workflow ownership, composition-first shell strategy, driver allowlist and
  verification policy.
- `docs/migration/feature-inventory.md` — inventory of all 73 source GUI Python
  files, 21 consumed driver modules, assets and GUI-related tests, with
  dispositions and per-file migration state.
- `docs/gui-migration-plan.md` — recorded completed foundation work and open
  gates.
- `dpo4desk/backend/models.py` — typed identity, capability, waveform metadata
  and waveform trace DTOs.
- `dpo4desk/backend/errors.py` — application-facing errors and driver error
  translation vocabulary.
- `dpo4desk/backend/validation.py` — channel, point-count and timeout validation.
- `dpo4desk/backend/protocol.py` — expanded `ScopeBackend` contract, including
  resource discovery/construction, capabilities, identity and waveform data.
- `dpo4desk/backend/simulator.py` — deterministic offline backend with PNG and
  waveform generation plus reproducible fault injection.
- `dpo4desk/backend/driver.py` — lazy real-driver adapter with error mapping,
  cleanup, typed waveform conversion and no raw scope return.
- `dpo4desk/ui/workers/__init__.py` — dedicated Qt thread-pool runner that
  keeps backend I/O off the GUI thread.
- `dpo4desk/ui/shell.py` — shallow composed `QMainWindow` with page navigation
  and explicit migration placeholders.
- `dpo4desk/ui/pages/connection.py` — backend-backed Connection page:
  resource listing, Ethernet resource construction, connect/disconnect,
  identity, capabilities and PNG preview.
- `dpo4desk/app.py` — CLI with `--simulator` and `--startup-check`.
- `tests/` — contract, simulator, mocked-driver adapter, import-boundary and
  Qt connection-page tests.
- `.github/workflows/ci.yml` — added Ruff format, `pip check` and offscreen
  application smoke gates; existing Linux/Python matrix retained.
- `.gitignore` — excludes local environments, caches, wheels and build output.

### Commands and results

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `21 passed in 0.89s`
- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `22 files already formatted`
- `uv pip check --python .venv/bin/python`
  - exit code: 0
  - result: `All installed packages are compatible`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: application started and exited; local environment printed
    `Fontconfig error: No writable cache directories` warnings only.

### Feature inventory and gates

- Source GUI Python files: 73.
- Source GUI LOC: 19,935.
- Source GUI files importing driver modules: 55; import statements: 108.
- Driver top-level modules consumed by GUI: 21.
- Contract tests: simulator and fake-driver adapter both pass the same contract
  helper.
- Import boundary: every production module except
  `dpo4desk/backend/driver.py` is checked against forbidden driver/VISA import
  roots; the adapter is checked for lazy imports.
- Gate 1 (inventory): initial dispositions recorded for all source GUI files;
  test mapping remains a per-slice reference task.
- Gate 3 (simulator/contract): PASS locally.
- Gate 4 (launch disconnected and simulator connect): PASS locally via Qt tests
  and the offscreen smoke run.

### Failures, limitations and follow-up

- Hosted CI was not executed from this environment (previous unauthenticated
  GitHub API access returned 404). The local checks above are not a substitute
  for hosted CI evidence.
- `.venv` created by `uv` has no `pip` module, so `python -m pip check` could
  not run locally; `uv pip check` was used instead. CI retains `python -m pip
  check` in its pip-based environment.
- The offscreen launch emitted fontconfig cache warnings in the local sandbox;
  the process exited 0. These are environment warnings, not GUI test failures.
- Only the Connection page is migrated. All other pages are explicit
  placeholders and must not be treated as complete.
- The persistent-session worker parity (cancellation, retained sessions and
  reconnect semantics) is not complete; the current runner is a bounded
  background task runner.
- No real-driver adapter smoke test was run against the pinned driver package;
  the adapter is currently exercised with a fake public-API driver.
- No wheel or Windows validation has been run yet.

### Safety statement

- Physical hardware accessed: NO.
- VISA/network instrument session opened: NO.
- Source repository modified: NO.
- Simulator or CI evidence is not physical HIL evidence.

### Next phase recommendation

1. Add the acquisition/waveform page against the same backend and simulator.
2. Port preferences with a DPO4Desk-scoped namespace and migration from the
   existing DPO4000Utils preferences file.
3. Replace the task runner with the persistent-session worker semantics needed
   for retained connections, cancellation and reconnect.
4. Add the real-driver-extra CI job and verify the pinned driver import.
5. Continue the remaining feature slices from the inventory.
