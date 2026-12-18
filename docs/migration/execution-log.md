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

## 2026-12-18 — preferences, output configuration and connection UI integration

- **Run ID:** 2026-12-18-preferences-slice-02
- **Date/time UTC:** 2026-12-18T04:18:33Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 1 shared GUI utilities and Stage 2 connection polish
- **Status:** PARTIAL — local checks pass; remaining pages and persistence edge
  cases remain.

### Changes

- `dpo4desk/config.py` — ported framework-neutral filename/output-path helpers.
- `dpo4desk/preferences.py` — ported `GuiPreferences` under the DPO4Desk
  namespace; added read-only legacy migration from `DPO4000Utils`, atomic save,
  empty default VISA resource, and platform directory handling.
- `dpo4desk/ui/pages/connection.py` — applies persisted timeout/resource/
  Ethernet values and collects them for saving.
- `dpo4desk/ui/shell.py` — loads preferences, persists them on close and owns
  the bounded preference-save failure path.
- `tests/test_config.py`, `tests/test_preferences.py`,
  `tests/test_ui_connection.py` — ported output/preference behavior tests,
  legacy migration tests and GUI preference round-trip checks.

### Commands and results

- `.venv/bin/ruff format dpo4desk tests`
  - exit code: 0
  - result: 26 files left unchanged.
- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `34 passed in 0.92s`

### Notes

- The default VISA resource is now empty rather than the historical hard-coded
  serial resource. Existing legacy preferences still preserve the old value
  when migrated.
- The new preference file is written under `DPO4Desk`; the `DPO4000Utils` file
  is read only and is never modified or deleted by this migration.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — acquisition control and waveform display slice

- **Run ID:** 2026-12-18-acquisition-slice-03
- **Date/time UTC:** 2026-12-18T04:22:52Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 2 acquisition vertical slice
- **Status:** PARTIAL — acquisition control/state and waveform read/plot pass
  locally; full acquisition setup and persistent-session parity remain.

### Changes

- `dpo4desk/backend/protocol.py` — added acquisition state/control methods and
  capability flag.
- `dpo4desk/backend/models.py` — added `supports_acquisition_control` to
  capabilities.
- `dpo4desk/backend/simulator.py` — deterministic acquisition state, control
  actions, control-failure fault injection and disconnect reset.
- `dpo4desk/backend/driver.py` — maps public driver acquisition methods and
  reports acquisition-control capability.
- `dpo4desk/ui/pages/acquisition.py` — Run/Stop/Single/Continuous/Force,
  state readback, channel/point selection and bounded waveform read.
- `dpo4desk/ui/widgets/waveform_plot.py` — pure Qt waveform plot for
  pre-decimated display points.
- `dpo4desk/ui/shell.py` — wires the Acquisition page to connection state and
  shutdown.
- `dpo4desk/ui/workers/__init__.py` — shutdown suppresses queued callbacks.
- `tests/test_ui_acquisition.py`, contract/adapter/simulator tests — acquisition
  state transitions, waveform display and fault coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `30 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `36 passed in 1.02s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- Waveform display decimation happens in the backend worker operation; the plot
  receives bounded precomputed points and the GUI thread performs no instrument
  I/O.
- Acquisition setup/configuration controls and hardware timing semantics have not
  yet been migrated.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — channel labels and configuration slice

- **Run ID:** 2026-12-18-channels-slice-04
- **Date/time UTC:** 2026-12-18T04:26:52Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 channel configuration slice
- **Status:** PARTIAL — labels and channel configuration pass locally; MATH
  configuration and persistent-session parity remain.

### Changes

- `dpo4desk/backend/models.py` — added `ChannelConfiguration` and
  `supports_channel_configuration`.
- `dpo4desk/backend/protocol.py` — added channel configuration and label
  methods.
- `dpo4desk/backend/simulator.py` — deterministic CH1..CH4 configuration and
  labels, reset on connect and channel-configuration fault injection.
- `dpo4desk/backend/driver.py` — maps public driver channel models and label
  methods, including driver response conversion and capability detection.
- `dpo4desk/ui/pages/channels.py` — CH1..CH4 labels plus display/scale/
  position/offset/coupling/bandwidth/invert/probe-gain configuration.
- `dpo4desk/ui/shell.py` — adds the Channels page to navigation and lifecycle.
- `tests/test_ui_channels.py`, contract/adapter/simulator tests — label,
  configuration, readback and fault coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `32 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `38 passed in 1.11s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- The channel readback conversion uses `None` for missing or unparseable
  optional values instead of fabricating metadata.
- The source MATH configuration sub-card is not yet migrated; the Channels
  page explicitly remains partial in the feature inventory.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — MATH configuration slice

- **Run ID:** 2026-12-18-math-slice-05
- **Date/time UTC:** 2026-12-18T04:29:02Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 MATH configuration slice
- **Status:** PARTIAL — MATH read/apply passes locally; trigger, measurement and
  the remaining workflows remain.

### Changes

- `dpo4desk/backend/models.py` — added `MathConfiguration` and
  `supports_math_configuration`.
- `dpo4desk/backend/protocol.py` — added MATH configuration read/apply methods.
- `dpo4desk/backend/simulator.py` — deterministic MATH display/expression/
  scale/position state, reset on connect and fault injection.
- `dpo4desk/backend/driver.py` — maps public driver MATH configuration and
  capability detection.
- `dpo4desk/ui/pages/channels.py` — added MATH display, expression, scale and
  position controls plus read/apply actions.
- `tests/test_ui_channels.py`, contract/adapter/simulator tests — MATH
  round-trip, readback and fault coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `32 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `39 passed in 1.13s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- MATH conversion rejects non-mapping driver responses and uses `None` for
  missing or unparseable optional values.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — measurement slots slice

- **Run ID:** 2026-12-18-measurement-slice-06
- **Date/time UTC:** 2026-12-18T04:32:29Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 measurement slice
- **Status:** PARTIAL — MEAS1..MEAS8 read/apply/value/disable pass locally;
  trigger and the remaining workflows remain.

### Changes

- `dpo4desk/backend/models.py` — added `MeasurementConfiguration`,
  `MeasurementSetup`, `MeasurementReading` and `supports_measurements`.
- `dpo4desk/backend/validation.py` — added measurement-slot validation.
- `dpo4desk/backend/protocol.py` — added measurement setup/read/apply/disable
  methods.
- `dpo4desk/backend/simulator.py` — deterministic eight-slot measurement state,
  value generation, disable behavior and fault injection.
- `dpo4desk/backend/driver.py` — maps public driver measurement APIs, converts
  readback, parses numeric values and advertises capability.
- `dpo4desk/ui/pages/measurement.py` — MEAS1..MEAS8 table, configuration
  editor, read-back, value read, disable-slot and disable-all actions.
- `dpo4desk/ui/shell.py` — adds the Measurement page to navigation/lifecycle.
- `tests/test_ui_measurement.py`, contract/adapter/simulator tests — slot
  round-trip, reading, disable and fault coverage.

### Commands and results

- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `34 files already formatted`
- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `41 passed in 1.25s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- Measurement values are returned as raw strings plus a parsed optional float;
  the unit is left unset rather than guessed because the driver marks unit
  readback as not yet HIL-qualified.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — trigger and horizontal position slice

- **Run ID:** 2026-12-18-trigger-slice-07
- **Date/time UTC:** 2026-12-18T04:36:14Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 trigger slice
- **Status:** PARTIAL — edge trigger/state and horizontal position pass locally;
  advanced trigger types, acquisition setup and the remaining workflows remain.

### Changes

- `dpo4desk/backend/models.py` — added `TriggerConfiguration`, `supports_trigger`
  and `supports_horizontal_position`.
- `dpo4desk/backend/protocol.py` — added trigger-state, trigger-configuration,
  edge-trigger, horizontal-position and horizontal-nudge methods.
- `dpo4desk/backend/simulator.py` — deterministic edge trigger and horizontal
  state, trigger-state changes across acquisition actions and fault injection.
- `dpo4desk/backend/driver.py` — maps public driver trigger/horizontal APIs,
  converts trigger readback and advertises capabilities.
- `dpo4desk/ui/pages/trigger.py` — trigger-state readback, edge-trigger
  read/apply and horizontal-position read/set/nudge/center actions.
- `dpo4desk/ui/shell.py` — adds the Trigger page to navigation/lifecycle.
- `tests/test_ui_trigger.py`, contract/adapter/simulator tests — state,
  edge-trigger, horizontal-position and fault coverage.

### Commands and results

- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `36 files already formatted`
- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `43 passed in 1.44s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- Only the EDGE trigger subset is editable; advanced pulse/logic/video trigger
  configuration and sequence/trigger-holdoff controls remain unmigrated.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — acquisition setup slice

- **Run ID:** 2026-12-18-acquisition-setup-slice-08
- **Date/time UTC:** 2026-12-18T04:39:56Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 acquisition setup slice
- **Status:** PARTIAL — acquisition mode/average-count/record-length setup
  passes locally; remaining workflows and hardware qualification remain.

### Changes

- `dpo4desk/backend/models.py` — added `AcquisitionConfiguration` and
  `supports_acquisition_setup`.
- `dpo4desk/backend/protocol.py` — added acquisition setup read/apply methods.
- `dpo4desk/backend/simulator.py` — deterministic mode/average/record-length
  state, validation, reset on connect and fault injection.
- `dpo4desk/backend/driver.py` — maps public driver acquisition setup,
  converts readback and advertises capability.
- `dpo4desk/ui/pages/acquisition.py` — mode, average-count and record-length
  controls with read/apply actions and average-count enablement.
- `tests/test_ui_acquisition.py`, contract/adapter/simulator tests — setup
  round-trip, enablement and fault coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `36 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `44 passed in 1.43s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- Record-length UI labels (`1k`, `10k`, `100k`, `1M`, `10M`) are converted to
  point counts at the GUI boundary; readback is converted back to labels.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — display settings slice

- **Run ID:** 2026-12-18-display-slice-09
- **Date/time UTC:** 2026-12-18T04:42:39Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 display settings slice
- **Status:** PARTIAL — display read/apply/screen-message clear pass locally;
  remaining workflows and packaging remain.

### Changes

- `dpo4desk/backend/models.py` — added `DisplayConfiguration` and
  `supports_display_settings`.
- `dpo4desk/backend/protocol.py` — added display read/apply and screen-message
  clear methods.
- `dpo4desk/backend/simulator.py` — deterministic intensity/persistence/
  message state, reset on connect and fault injection.
- `dpo4desk/backend/driver.py` — maps public driver display methods, converts
  readback and advertises capability.
- `dpo4desk/ui/pages/display.py` — intensity, persistence, screen-message
  read/apply/clear controls.
- `dpo4desk/ui/shell.py` — adds the Display page to navigation/lifecycle.
- `tests/test_ui_display.py`, contract/adapter/simulator tests — display
  round-trip, message clear and fault coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `38 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `46 passed in 1.50s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- Display persistence accepts AUTO/MINIMUM/INFINITE/CLEAR and numeric time
  values; the GUI passes strings through to the adapter validation.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — file export and scope-settings slice

- **Run ID:** 2026-12-18-file-slice-10
- **Date/time UTC:** 2026-12-18T04:47:17Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 file/export and settings slice
- **Status:** PARTIAL — PNG, waveform CSV, settings save and validated settings
  restore pass locally; factory-default restore is deliberately deferred.

### Changes

- `dpo4desk/backend/errors.py` — added `FileOperationError` and
  `SettingsFileError`.
- `dpo4desk/backend/models.py` — added `SettingsRestoreResult` and
  file-export/settings-file capability flags.
- `dpo4desk/backend/protocol.py` — added screenshot save, waveform CSV save,
  settings save and settings apply methods.
- `dpo4desk/backend/simulator.py` — deterministic file writes/settings JSON
  load, overwrite refusal, validation and fault injection.
- `dpo4desk/backend/driver.py` — maps public driver hardcopy, waveform-CSV and
  settings APIs, including the driver's inverse overwrite-confirmation flag.
- `dpo4desk/ui/pages/file.py` — generated output paths, PNG/CSV/settings save,
  overwrite confirmation, confirmed validated settings restore and output-folder
  preference collection.
- `dpo4desk/ui/shell.py` — adds the File page and wires connection/lifecycle.
- `tests/test_ui_file.py`, contract/adapter/simulator tests — write, overwrite,
  invalid-file and restore coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `40 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `50 passed in 1.62s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- The adapter passes `ask_before_overwrite=not overwrite` to the driver because
  the driver's legacy keyword has the inverse meaning of the target API.
- Restoring a settings file requires an explicit confirmation checkbox in the
  UI. Factory-default setup restore remains deferred for separate safety review;
  it is not exposed in the migrated File page.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — trend workflow and page slice

- **Run ID:** 2026-12-18-trend-slice-11
- **Date/time UTC:** 2026-12-18T04:50:42Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A20 trend workflow and page
- **Status:** PARTIAL — trend model, polling page and CSV logging pass locally;
  the remaining automation/logger/recipe/evidence/export/live-log workflows remain.

### Changes

- `dpo4desk/workflows/trend.py` — ported the pure bounded trend model and
  spike-preserving decimation.
- `dpo4desk/workflows/measurement_logging.py` — ported A5 CSV measurement
  logging and refactored it to the backend contract.
- `dpo4desk/workflows/__init__.py` — workflow package exports.
- `dpo4desk/ui/widgets/trend_plot.py` — multi-series trend plot for decimated
  snapshots.
- `dpo4desk/ui/pages/trend.py` — slot selection, poll interval/capacity/render
  window controls, backpressure, freeze/clear and optional CSV logging.
- `dpo4desk/ui/shell.py` — adds the Trend page to navigation/lifecycle.
- `tests/test_workflows_trend.py`, `tests/test_workflows_measurement_logging.py`,
  `tests/test_ui_trend.py` — model, logging and page coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `48 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `67 passed in 1.81s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- The trend page no longer imports driver modules; it consumes `dpo4desk`
  workflows and backend measurement reads.
- The source's optional measurement-unit legend is not migrated because the
  backend deliberately leaves units unset until that readback is qualified.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — rules and scientific-export workflow port

- **Run ID:** 2026-12-18-rules-export-workflows-12
- **Date/time UTC:** 2026-12-18T04:55:22Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 workflow port
- **Status:** PARTIAL — A16 rules and A21 scientific export/import workflows pass
  locally; their GUI pages and the remaining workflows remain.

### Changes

- `dpo4desk/backend/models.py` — waveform samples are now an `array` preserving
  the raw sample typecode; added `time_values()` / `voltage_values()`.
- `dpo4desk/backend/simulator.py` and `dpo4desk/backend/driver.py` — preserve
  raw sample arrays across the backend boundary.
- `dpo4desk/workflows/rules.py` — ported the pure A16 rules engine.
- `dpo4desk/workflows/scientific_export.py` — ported A21 export/import and
  retargeted it to `WaveformTrace`/`WaveformPreamble`.
- `dpo4desk/workflows/__init__.py` — exports the new workflow APIs.
- `tests/test_workflows_rules_*.py`,
  `tests/test_workflows_scientific_export*.py` — ported rules and export
  coverage.
- `tests/backend_contract_cases.py` — asserts raw-array preservation and
  scaled-value helpers.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `55 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `111 passed in 2.00s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- The raw-array waveform change is a prerequisite for lossless scientific
  export, evidence bundles and dataset logging.
- The scientific-export workflow is ported but its GUI page is not yet built.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — scientific export page and acquisition context

- **Run ID:** 2026-12-18-export-page-13
- **Date/time UTC:** 2026-12-18T04:59:03Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A21 export page and export metadata
- **Status:** PARTIAL — Export page, enabled-channel reads and acquisition
  context pass locally; evidence, automation, logger and remaining pages remain.

### Changes

- `dpo4desk/backend/models.py` and `protocol.py` — added enabled-channel
  waveform reads, horizontal-scale readback and corresponding capabilities.
- `dpo4desk/backend/simulator.py` and `driver.py` — implement/map enabled
  waveform reads and horizontal scale.
- `dpo4desk/workflows/acquisition_context.py` — ported A21 read-only context
  collection to the backend contract.
- `dpo4desk/ui/pages/scientific_export.py` — format/record-size/storage/context
  controls, output path and background NPZ/DPOZ export.
- `dpo4desk/ui/shell.py` — adds the Export page to navigation/lifecycle.
- `tests/test_workflows_acquisition_context.py`, `tests/test_ui_export.py`,
  contract/simulator/adapter tests — context, enabled-channel, scale and export
  coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `59 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `113 passed in 2.06s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- The Export page captures enabled channels through `read_enabled_waveforms`,
  records producer/identity metadata and optional acquisition context, and
  writes the archive on the backend worker.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — recipe and evidence workflow port

- **Run ID:** 2026-12-18-recipe-evidence-workflows-14
- **Date/time UTC:** 2026-12-18T05:03:17Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A15/A18 workflow port
- **Status:** PARTIAL — recipe and evidence workflows and pure-model tests pass
  locally; their GUI pages and the remaining workflows remain.

### Changes

- `dpo4desk/workflows/recipe.py` — ported the A15 recipe model/sequencer and
  switched config coercion to target models.
- `dpo4desk/workflows/evidence.py` — ported A18 evidence bundles and retargeted
  waveform checks to `WaveformTrace`.
- `dpo4desk/workflows/__init__.py` — exports recipe/evidence APIs.
- `tests/test_workflows_recipe_*.py`,
  `tests/test_workflows_evidence_*.py` — ported model/workflow tests and the
  recipe fixture; source-GUI-only test was omitted until the target page exists.
- `tests/data/a15_recipe_minimal.json` — fixture copied for the ported tests.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `81 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `224 passed in 2.24s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- Recipe config coercion now recognizes the target acquisition/channel/display/
  math/measurement configuration models. Recipe steps referring to unmigrated
  bus/reference/advanced-trigger operations will fail preflight until those
  backend operations and target models exist.
- The source evidence GUI-behavior test was not copied because it imports the
  unmigrated composition Evidence page; it will return with that page slice.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — recipe page and backend target

- **Run ID:** 2026-12-18-recipe-page-15
- **Date/time UTC:** 2026-12-18T05:07:17Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 Recipe GUI slice
- **Status:** PARTIAL — recipe load/save/run/progress and pause/resume/cancel
  controls pass locally; evidence page, automation/logger and remaining work
  remain.

### Changes

- `dpo4desk/workflows/recipe_target.py` — recipe-compatible facade over the
  backend with method aliases for the supported operations.
- `dpo4desk/workflows/__init__.py` — exports `BackendRecipeTarget`.
- `dpo4desk/ui/pages/recipe.py` — JSON load/save, step table, backend-worker run,
  progress signals and pause/resume/cancel actions.
- `dpo4desk/ui/shell.py` — adds the Recipe page to navigation/lifecycle.
- `tests/test_workflows_recipe_target.py`, `tests/test_ui_recipe.py` — target
  facade, recipe execution and Qt page coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `85 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `226 passed in 2.32s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- Recipe steps for unmigrated bus/reference/advanced-trigger operations still
  fail preflight; supported acquisition/channel/MATH/display/measurement/file
  operations execute through the backend.
- Progress callbacks are emitted as Qt signals from the worker and applied on
  the GUI thread.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — evidence page and setup readback

- **Run ID:** 2026-12-18-evidence-page-16
- **Date/time UTC:** 2026-12-18T05:11:10Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A18 Evidence GUI slice
- **Status:** PARTIAL — evidence capture, bundle verification and setup readback
  pass locally; rule-set evidence, automation/logger, live-view/log and
  packaging/CI remain.

### Changes

- `dpo4desk/backend/models.py` — added `supports_scope_setup_readback`.
- `dpo4desk/backend/protocol.py` — added setup-string readback.
- `dpo4desk/backend/simulator.py` and `driver.py` — implement/map setup-string
  readback; adapter uses the driver's public settings helper.
- `dpo4desk/ui/pages/recipe.py` — emits the completed recipe result for
  downstream evidence capture.
- `dpo4desk/ui/pages/evidence.py` — screen/waveform/setup selection, points,
  output path, save/cancel and bundle result reporting.
- `dpo4desk/ui/shell.py` — adds the Evidence page and wires recipe-result
  handoff, connection state and shutdown.
- `tests/test_ui_evidence.py` — recipe→evidence bundle end-to-end Qt test with
  bundle verification.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `87 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `227 passed in 2.43s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- The evidence page currently records recipe results without an A16 rule-set
  evaluation; rule selection/result capture remains pending.
- Setup capture uses the adapter's public driver helper call, so the GUI still
  has no raw SCPI/VISA access.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — automation and logger workflow ports

- **Run ID:** 2026-12-18-automation-logger-workflows-17
- **Date/time UTC:** 2026-12-18T05:17:00Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A1–A12/L1–L14 workflow port
- **Status:** PARTIAL — automation/logger model and format workflows pass locally;
  composed automation/logger pages, live view/log, persistent-session parity
  and packaging/CI remain.

### Changes

- `dpo4desk/workflows/automation/` — ported A1–A12 artifact, bundle, burst,
  conditional, limits, periodic, profile, recovery, reporting, retention,
  triggered and waveform-logging modules.
- `dpo4desk/workflows/logger/` — ported L1–L14 buffering, CSV/BUS streams,
  dpo4log, health, profiles, producer, reporting, retention, rotation, output
  and sync modules.
- `dpo4desk/workflows/compat.py` — target transport-error and measurement-slot
  compatibility helpers.
- `dpo4desk/workflows/waveform_utils.py` — waveform request/source/encoding/
  width normalization helpers.
- `dpo4desk/workflows/recipe_target.py` — facade additions for backend
  acquisition state, waveform-request reads and encoding/sample-width reads.
- `dpo4desk/backend/{protocol,simulator,driver}.py` — optional encoding and
  sample-width waveform read parameters.
- Ported automation/logger model tests; source-GUI-only contract tests were
  omitted until the target pages exist.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `153 files already formatted`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `347 passed in 2.87s`
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- Automation and logger GUI widgets/review windows are still pending; the ported
  workflows are not yet wired to navigation.
- Source GUI contract tests were not copied because they inspect unmigrated
  source-window files; they will return with the corresponding page slices.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — wheel packaging, theme asset and CI expansion

- **Run ID:** 2026-12-18-packaging-ci-18
- **Date/time UTC:** 2026-12-18T05:19:47Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 4 packaging and CI
- **Status:** PARTIAL — wheel and driver-extra installation verified locally;
  Windows and hosted CI jobs are configured but not yet observed running.

### Changes

- `dpo4desk/ui/assets/theme.qss` — packaged dark theme copied into the target
  UI asset directory and applied by the shell.
- `pyproject.toml` — includes theme package data and `build` in the development
  extra.
- `.github/workflows/ci.yml` — adds Windows tests/smoke, clean-wheel build and
  install, and installed-driver-extra jobs alongside the Linux matrix.
- `tests/test_ui_theme.py` — verifies the shell applies the packaged stylesheet.

### Commands and results

- `UV_CACHE_DIR=.uv-cache .venv/bin/python -m build --wheel --outdir /tmp/dpo4desk-dist`
  - exit code: 0
  - result: built `dpo4desk-0.1.0-py3-none-any.whl`; wheel contains 77 files,
    42 workflow modules and `dpo4desk/ui/assets/theme.qss`.
- Clean wheel environment:
  - installed the wheel with `uv pip install` into `/tmp/dpo4desk-wheel-venv`;
  - `QT_QPA_PLATFORM=offscreen ... -m dpo4desk.app --simulator --startup-check`
    exited 0.
- Driver-extra environment:
  - installed `-e ".[driver,dev]"` into `/tmp/dpo4desk-driver-venv` from the
    pinned driver commit;
  - imported `dpo4000_utils` and `TektronixDriverBackend`;
  - `QT_QPA_PLATFORM=offscreen ... -m pytest -q` passed 347 tests;
  - offscreen simulator smoke exited 0.
- `UV_CACHE_DIR=.uv-cache uv pip check --python .venv/bin/python`
  - result: `Checked 19 packages in 1ms. All installed packages are compatible`.
- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `154 files already formatted`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `348 passed in 3.08s`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited; local fontconfig cache warnings only.

### Notes

- The wheel and driver-extra checks were local; they are not hosted CI results.
- The Windows CI job is configured but was not executed in this environment.
- The driver extra install only imported the driver package and adapter; it did
  not open a VISA resource or access physical hardware.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — Automation and Logger pages

- **Run ID:** 2026-12-18-automation-logger-pages-19
- **Date/time UTC:** 2026-12-18T05:25:04Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 composed Automation/Logger pages
- **Status:** PARTIAL — periodic image automation and core logger sessions pass
  locally; additional automation modes, logger profile/retention/reporting UI,
  live view/log, persistent-session parity and hosted CI/HIL remain.

### Changes

- `dpo4desk/ui/pages/automation.py` — periodic image capture page with interval,
  output folder/prefix, run-once/start/pause/resume/stop, run limits and
  controller statistics.
- `dpo4desk/ui/pages/logger.py` — waveform/measurement/mixed logger page with
  source selection, interval, point count, destination/output formats,
  start/pause/resume/stop and runtime counters.
- `dpo4desk/ui/shell.py` — adds Automation and Logger pages, connection-state
  wiring and shutdown.
- `dpo4desk/workflows/recipe_target.py` — normalizes `CH1`-style waveform
  sources before calling the backend waveform-read contract.
- `tests/test_ui_automation.py`, `tests/test_ui_logger.py` — page integration,
  run-once, pause/resume/stop, output-file and disconnect coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `158 files already formatted`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `350 passed in 3.31s`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited.

### Notes

- The Automation page currently exposes the periodic-image A1 workflow with A8
  run limits; triggered/burst/conditional/logging/profiles/retention/reporting
  panels remain pending.
- The Logger page uses the ported producer and output-session workflows. BUS
  mode is not exposed because the backend has no decoded-BUS contract.
- The logger integration exposed and fixed a facade bug where `CH1` sources were
  passed to the backend's numeric channel contract.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — Live View workflow/page and Log page

- **Run ID:** 2026-12-18-live-view-log-20
- **Date/time UTC:** 2026-12-18T05:30:21Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A22 live view and application Log page
- **Status:** PARTIAL — live streaming and log page pass locally; remaining
  automation modes, logger profile/retention/reporting UI, worker parity and
  hosted CI/HIL remain.

### Changes

- `dpo4desk/workflows/live_stream.py` — ported the A22 stream config/state,
  engine, decimation and backend capture group/frame helpers.
- `dpo4desk/workflows/waveform_utils.py` — added target waveform alignment
  validation.
- `dpo4desk/ui/widgets/live_waveform_plot.py` — multi-channel waveform plot.
- `dpo4desk/ui/pages/live_view.py` — source selection, capture settings,
  start/pause/resume/stop, status and live plot.
- `dpo4desk/ui/pages/log.py` — rolling read-only application message log.
- `dpo4desk/ui/shell.py` — replaces pending placeholders with Live View and Log
  pages and fans status messages into the Log page.
- `tests/test_workflows_live_stream.py`,
  `tests/test_ui_live_view.py`, `tests/test_ui_log.py` — workflow, page and
  status-log coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `165 files already formatted`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `355 passed in 3.62s`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited.

### Notes

- The Live View page uses the ported A22 engine with the backend worker and a
  multi-channel plot widget. It does not expose automatic reconnect, matching
  the A22 v1 restriction.
- The composed shell no longer has pending placeholder pages; remaining work is
  additional automation/logger UI, worker parity and hosted/hardware evidence.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — backend worker cancellation and lifecycle parity

- **Run ID:** 2026-12-18-worker-parity-21
- **Date/time UTC:** 2026-12-18T05:31:53Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 2 worker/session parity
- **Status:** PARTIAL — serialized worker, queued cancellation and shutdown
  suppression pass locally; additional automation/logger UI and hosted/HIL
  evidence remain.

### Changes

- `dpo4desk/ui/workers/__init__.py` — added `cancel(task_id)` and `pending`;
  queued tasks are removed with `QThreadPool.tryTake`, while already-started
  tasks suppress completion callbacks. Shutdown clears pending task references.
- `tests/test_ui_workers.py` — queued cancellation, running-task cancellation,
  shutdown callback suppression and post-shutdown submission coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `166 files already formatted`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `358 passed in 3.92s`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited.

### Notes

- The backend object remains the persistent-session owner; the dedicated
  single-thread runner serializes operations. Page-level recipe/evidence/logging
  cancel events remain cooperative, because an in-flight instrument transfer
  cannot be safely interrupted.
- Disconnect handling remains page-specific and is covered by the page tests.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — post-migration wheel and driver-extra re-verification

- **Run ID:** 2026-12-18-post-migration-packaging-22
- **Date/time UTC:** 2026-12-18T05:33:00Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Packaging re-verification after all page/workflow slices
- **Status:** PASS for local wheel and driver-extra checks; hosted CI and physical
  HIL remain unverified.

### Commands and results

- `.venv/bin/python -m build --wheel --outdir /tmp/dpo4desk-dist2`
  - exit code: 0
  - result: built `dpo4desk-0.1.0-py3-none-any.whl` with 83 files; required
    theme, page, live-stream, automation, logger and worker modules all present.
- Clean wheel venv:
  - installed the rebuilt wheel into `/tmp/dpo4desk-wheel-venv2`;
  - offscreen simulator smoke exited 0.
- Driver-extra venv:
  - refreshed editable `.[driver,dev]` install from the pinned driver commit;
  - `QT_QPA_PLATFORM=offscreen ... -m pytest -q` passed 358 tests;
  - offscreen simulator smoke exited 0.
- `.venv` final checks:
  - `ruff check dpo4desk tests` — `All checks passed!`
  - `ruff format --check dpo4desk tests` — `166 files already formatted`
  - `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` — `358 passed`
  - offscreen simulator smoke — exit 0.

### Notes

- The packaging checks were local; no hosted CI run is claimed.
- The driver-extra environment installed the driver but did not connect to a
  VISA resource.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — waveform-record automation mode

- **Run ID:** 2026-12-18-automation-waveform-23
- **Date/time UTC:** 2026-12-18T05:35:34Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A3 waveform logging UI
- **Status:** PARTIAL — waveform-record CSV logging passes locally; triggered,
  burst, conditional and profile/retention/reporting UI remain.

### Changes

- `dpo4desk/ui/pages/automation.py` — added full-record waveform CSV capture
  using the ported A3 `save_full_record_csv` workflow and backend facade.
- `dpo4desk/workflows/recipe_target.py` — accepts the legacy `point_count`
  keyword on single-CSV saves so ported automation workflows can call it.
- `tests/test_ui_automation.py` — added waveform CSV capture and content checks.
- Documentation updated to note that measurement logging is covered by the
  Logger page's measurement mode.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests`
  - exit code: 0
  - result: `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests`
  - exit code: 0
  - result: `166 files already formatted`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
  - exit code: 0
  - result: `358 passed in 3.91s`.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  - exit code: 0
  - result: started and exited.

### Notes

- The automation waveform option writes one full-record CSV using the current
  output folder and filename prefix; it does not start a periodic waveform
  schedule.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — real driver-extra compatibility test

- **Run ID:** 2026-12-18-driver-extra-compat-24
- **Date/time UTC:** 2026-12-18T05:37:39Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Driver-extra compatibility verification
- **Status:** PASS in the locally installed driver environment; the test skips
  when the optional driver is absent.

### Changes

- `tests/test_driver_extra_compatibility.py` — validates the real
  `DPO4000Scope` public methods used by the adapter, the public setup helper,
  resource listing, and adapter construction without connecting.
- `.github/workflows/ci.yml` — driver-extra job runs the compatibility test
  explicitly before the full suite.

### Commands and results

- Main environment:
  - `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`
    — `358 passed, 1 skipped` (driver optional).
  - `ruff check dpo4desk tests` — `All checks passed!`
  - `ruff format --check dpo4desk tests` — `167 files already formatted`.
- Driver-extra environment:
  - `QT_QPA_PLATFORM=offscreen ... -m pytest -q tests/test_driver_extra_compatibility.py`
    — `2 passed`.
  - Full driver-extra suite earlier in this round: `360 passed`.

### Notes

- The compatibility test inspects the installed driver class and constructs the
  adapter; it does not open a VISA resource or connect to hardware.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — final migration audit

- **Run ID:** 2026-12-18-final-audit-25
- **Date/time UTC:** 2026-12-18T05:39:00Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Final separation audit and report
- **Status:** Separation boundary and composed GUI/workflow migration verified
  offline; advanced legacy UI panels, hosted CI evidence and physical HIL
  remain as documented follow-ups.

### Changes

- `tests/test_ui_shell.py` — asserts the complete page order and absence of
  placeholder labels.
- `docs/migration/final-report.md` — final scope, migrated layers, verification
  evidence and remaining follow-ups.
- `README.md` — links the final migration report.

### Commands and results

- Main environment:
  - `ruff check dpo4desk tests` — `All checks passed!`
  - `ruff format --check dpo4desk tests` — `168 files already formatted`.
  - `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` —
    `359 passed, 1 skipped` (optional driver absent).
  - offscreen simulator smoke — exit 0.
- Driver-extra environment:
  - full suite — `361 passed`;
  - real-driver API compatibility test — passed;
  - offscreen simulator smoke — exit 0.
- Wheel:
  - rebuilt `dpo4desk-0.1.0-py3-none-any.whl` with 83 files;
  - all required theme, page, workflow and worker modules present;
  - clean wheel environment install and simulator smoke exited 0.

### Notes

- Separation boundary, imported driver confinement, typed backend contract,
  simulator, real adapter, composed pages, ported workflows, packaging and
  offline CI configuration are verified.
- Remaining work is explicitly listed in
  `docs/migration/final-report.md`; it is additional automation/logger UI parity
  and external hosted/HIL evidence, not a driver-boundary violation.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — conditional-capture automation mode

- **Run ID:** 2026-12-18-automation-conditional-26
- **Date/time UTC:** 2026-12-18T05:41:47Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A5/A6 conditional-capture UI
- **Status:** PARTIAL — conditional polling and artifact capture pass locally;
  triggered, burst and profile/retention/reporting UI remain.

### Changes

- `dpo4desk/ui/pages/automation.py` — added a Conditional capture panel with
  measurement slot, operator, threshold/high limit, consecutive-match count,
  cooldown, artifact action, poll and reset actions.
- `tests/test_ui_automation.py` — verifies a configured measurement fires a
  condition and writes an image artifact.
- Documentation and final report updated with the conditional-mode coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests` — `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests` — `168 files already formatted`.
- Main environment: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` —
  `359 passed, 1 skipped`.
- Driver-extra environment: full suite — `361 passed`.
- Offscreen simulator smoke — exit 0.

### Notes

- The conditional mode uses the ported evaluator and poll workflow through
  `BackendRecipeTarget`; it does not issue raw SCPI.
- A poll against a disabled measurement slot reports the structured invalid
  condition rather than clicking through to a capture.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — finite burst automation mode

- **Run ID:** 2026-12-18-automation-burst-27
- **Date/time UTC:** 2026-12-18T05:43:43Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Stage 3 A7 burst-capture UI
- **Status:** PARTIAL — finite burst capture and cancellation pass locally;
  triggered-image and profile/retention/reporting UI remain.

### Changes

- `dpo4desk/ui/pages/automation.py` — added burst count, delay, action,
  single-acquisition option, run/cancel controls and summary reporting.
- `tests/test_ui_automation.py` — verifies a two-event image burst completes
  and writes both artifacts.
- Documentation and final report updated with burst-mode coverage.

### Commands and results

- `.venv/bin/ruff check dpo4desk tests` — `All checks passed!`
- `.venv/bin/ruff format --check dpo4desk tests` — `168 files already formatted`.
- Main environment: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` —
  `359 passed, 1 skipped`.
- Driver-extra environment: full suite — `361 passed`.
- Offscreen simulator smoke — exit 0.

### Notes

- Burst events use the ported `run_burst_event` workflow and backend facade.
  The cancel event interrupts inter-event delays and in-flight Single waits.
- The Single-acquisition wait path is available but its completion behavior
  depends on the instrument; the simulator test uses artifact capture without a
  Single wait.
- No physical hardware, VISA session or source-repository modification was
  involved. Simulator/Qt evidence is not physical HIL evidence.

## 2026-12-18 — final wheel check after conditional/burst additions

- **Run ID:** 2026-12-18-final-wheel-28
- **Date/time UTC:** 2026-12-18T05:45:00Z
- **Agent/model:** DeepSeek Harness coding agent (deepseek-v4.1-flash-1214)
- **Source repository commit:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Target branch:** `feature/extract-gui-from-driver`
- **Phase:** Final packaging verification
- **Status:** PASS.

### Commands and results

- Rebuilt `/tmp/dpo4desk-dist4/dpo4desk-0.1.0-py3-none-any.whl`
  - exit code: 0
  - result: 83 files; theme, all composed pages, live-stream, automation,
    logger and worker modules present.
- Clean wheel environment install and `dpo4desk --simulator --startup-check`
  - exit code: 0.
- Main environment: `359 passed, 1 skipped` (optional driver absent).
- Driver-extra environment: `361 passed`.
- `ruff check` and `ruff format --check` passed.

### Notes

- No physical hardware, VISA session or source-repository modification was
  involved. Hosted CI and physical HIL remain unverified.
