# GUI feature inventory (initial)

- **Source:** `ami3go/Tektronix_DPO4000_utils` at `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Date:** 2026-12-18
- **Scope:** every Python file under `dpo4000_utils/gui` and `dpo4000_utils/gui_qt`, plus the driver modules consumed by GUI code.
- **Status of this inventory:** initial dispositions recorded. A file is `REBUILD` when its behavior is migrated into a new page/shell rather than copied with the legacy inheritance chain.

## Summary

| Measure | Count |
|---|---:|
| GUI Python files | 73 |
| GUI Python LOC | 19935 |
| GUI files importing driver modules | 55 |
| Driver import statements in GUI | 108 |
| Driver top-level modules referenced by GUI | 21 |
| Source test files referencing `gui_qt` | 66 |
| Source test files importing PySide6 | 22 |

Migration states: `not started` means no target code exists yet; `in progress` means the target slice exists but parity is not complete. States are updated as each slice lands.

Dispositions: `PORT` = port with limited edits; `ADAPT` = port while replacing driver/legacy dependencies; `REBUILD` = use behavior as the reference for a new composition page/shell; `REFERENCE` = not ported.

## Proposed target layout

```text
dpo4desk/
  app.py                     # QApplication bootstrap and CLI
  config.py                  # output naming/path helpers
  preferences.py             # DPO4Desk-scoped persisted preferences
  backend/
    protocol.py              # GUI-facing protocols
    models.py                # typed DTOs
    errors.py                # application-facing errors
    simulator.py             # deterministic offline backend
    driver.py                # only module allowed to import dpo4000_utils
  ui/
    shell.py                 # shallow QMainWindow composition
    controllers.py           # explicit cross-cutting controllers
    startup_debug.py
    pages/                   # connection, channels, acquisition, trigger,
                             # measurement, automation, logger, recipe,
                             # evidence, trend, export, live_view, file, display, log
    workers/scope_worker.py  # backend calls on a dedicated Qt worker thread
    assets/theme.qss, assets/dpo_scope_icon.ico
  workflows/
    automation/ logger/ recipe.py rules.py evidence.py trend.py
    scientific_export.py live_stream.py baselines/
```

## GUI source-file inventory

| Source file | LOC | Driver imports | Target | Disposition | State | Notes |
|---|---:|---:|---|---|---|---|
| `dpo4000_utils/gui/__init__.py` | 5 | 0 | `dpo4desk/__init__.py` | ADAPT | not started | Package doc/version only; do not copy GUI symbols. |
| `dpo4000_utils/gui/config.py` | 61 | 0 | `dpo4desk/config.py` | PORT | migrated | Framework-neutral output naming; no driver dependency. |
| `dpo4000_utils/gui/preferences.py` | 133 | 0 | `dpo4desk/preferences.py` | ADAPT | migrated | DPO4Desk namespace with read-only migration from the existing DPO4000Utils file. |
| `dpo4000_utils/gui_qt/__init__.py` | 13 | 0 | `dpo4desk/ui/__init__.py` | ADAPT | not started | Replace lazy `QtScopeWindow` export with the new shell. |
| `dpo4000_utils/gui_qt/acquisition_window.py` | 368 | 1 | `dpo4desk/ui/pages/acquisition.py` | REBUILD | in progress — run/stop/single/continuous/force, acquisition mode/average/record-length setup, waveform read/plot, trigger edge/horizontal controls migrated | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/api_window.py` | 359 | 1 | `dpo4desk/ui/pages/connection.py` | REBUILD | not started | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/automation_burst_window.py` | 484 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | in progress — finite burst capture with cancellation migrated | Legacy automation `automation_burst` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_conditional_review_window.py` | 72 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | in progress — conditional polling and cooldown behavior covered | Legacy automation `automation_conditional` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_conditional_window.py` | 469 | 2 | `dpo4desk/ui/pages/automation.py` | REBUILD | in progress — conditional-capture poll UI migrated | Legacy automation `automation_conditional` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_limits_review_window.py` | 45 | 0 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_limits` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_limits_window.py` | 268 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_limits` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_measurement_review_window.py` | 28 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_measurement` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_measurement_window.py` | 279 | 2 | `dpo4desk/ui/pages/logger.py` | REBUILD | in progress — measurement logging covered by Logger measurement mode | Legacy automation `automation_measurement` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_profiles_review_window.py` | 88 | 0 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_profiles` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_profiles_window.py` | 256 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_profiles` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_recovery_review_window.py` | 72 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_recovery` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_recovery_window.py` | 273 | 2 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_recovery` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_report_review_window.py` | 34 | 0 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_report` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_report_window.py` | 342 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_report` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_retention_review_window.py` | 72 | 0 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_retention` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_retention_window.py` | 471 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_retention` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_review_window.py` | 28 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | in progress — periodic-image review behavior covered; additional modes pending | Legacy automation `automation` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_trigger_bundle_window.py` | 366 | 2 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_trigger_bundle` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_trigger_review_window.py` | 127 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_trigger` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_trigger_window.py` | 421 | 1 | `dpo4desk/ui/pages/automation.py` | REBUILD | not started | Legacy automation `automation_trigger` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_waveform_window.py` | 215 | 2 | `dpo4desk/ui/pages/automation.py` | REBUILD | in progress — full-record waveform CSV logging migrated | Legacy automation `automation_waveform` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/automation_window.py` | 440 | 2 | `dpo4desk/ui/pages/automation.py` | REBUILD | in progress — periodic image automation and run limits migrated | Legacy automation `automation` behavior; preserve in the automation page/panels. |
| `dpo4000_utils/gui_qt/bus_window.py` | 498 | 2 | `dpo4desk/ui/pages/bus.py` | REBUILD | not started | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/collapsible_window.py` | 530 | 1 | `dpo4desk/ui/shell.py` | REBUILD | not started | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/composition/__init__.py` | 5 | 0 | `dpo4desk/ui/composition/__init__.py` | PORT | not started | Package marker. |
| `dpo4000_utils/gui_qt/composition/legacy_surface.py` | 340 | 1 | `dpo4desk/ui/composition/legacy_surface.py` | REFERENCE | not started | Do not port the inheritance adapter; use behavior as a parity oracle. |
| `dpo4000_utils/gui_qt/composition/pages/__init__.py` | 15 | 0 | `dpo4desk/ui/pages/__init__.py` | PORT | in progress — new page registry exists | Page registry. |
| `dpo4000_utils/gui_qt/composition/pages/connection.py` | 160 | 1 | `dpo4desk/ui/pages/connection.py` | ADAPT | in progress — new backend-backed page exists | Composition page; replace driver imports with backend services/models. |
| `dpo4000_utils/gui_qt/composition/pages/evidence.py` | 292 | 4 | `dpo4desk/ui/pages/evidence.py` | ADAPT | migrated — backend-driven evidence page exists | Composition page; replaced driver imports with backend services/models. |
| `dpo4000_utils/gui_qt/composition/pages/live_waveform.py` | 608 | 2 | `dpo4desk/ui/pages/live_view.py` | ADAPT | migrated — backend-driven live waveform page exists | Composition page; replaced driver imports with backend services/models. |
| `dpo4000_utils/gui_qt/composition/pages/recipe.py` | 523 | 2 | `dpo4desk/ui/pages/recipe.py` | ADAPT | migrated — backend-driven recipe load/run/progress page exists | Composition page; replaced driver imports with backend services/models. |
| `dpo4000_utils/gui_qt/composition/pages/scientific_export.py` | 185 | 2 | `dpo4desk/ui/pages/scientific_export.py` | ADAPT | migrated — backend-driven NPZ/DPOZ export page exists | Composition page; replaced driver imports with backend services/models. |
| `dpo4000_utils/gui_qt/composition/pages/trend.py` | 508 | 2 | `dpo4desk/ui/pages/trend.py` | ADAPT | migrated — backend-driven trend page exists | Composition page; replaced driver imports with backend services/models. |
| `dpo4000_utils/gui_qt/composition/pages/trigger.py` | 527 | 1 | `dpo4desk/ui/pages/trigger.py` | ADAPT | not started | Composition page; replace driver imports with backend services/models. |
| `dpo4000_utils/gui_qt/composition/services.py` | 307 | 1 | `dpo4desk/ui/controllers.py` | ADAPT | not started | Keep explicit controllers; replace surface delegates with backend/service dependencies. |
| `dpo4000_utils/gui_qt/composition/window.py` | 124 | 0 | `dpo4desk/ui/shell.py` | REBUILD | in progress — new composition shell exists | Rebuild the shallow shell and inject backend/controllers. |
| `dpo4000_utils/gui_qt/desktop_window.py` | 459 | 2 | `dpo4desk/ui/shell.py` | REBUILD | not started | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/display_window.py` | 250 | 1 | `dpo4desk/ui/pages/display.py` | REBUILD | in progress — intensity, persistence and screen-message settings migrated | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/enhanced_window.py` | 590 | 1 | `dpo4desk/ui/pages/channels.py` | REBUILD | in progress — CH1..CH4 labels, channel configuration and MATH configuration migrated | Legacy channel/MATH/display behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/logger_binary_window.py` | 173 | 3 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_binary` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_buffer_window.py` | 525 | 6 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_buffer` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_bus_window.py` | 138 | 2 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_bus` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_csv_window.py` | 111 | 3 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_csv` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_health_window.py` | 286 | 2 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_health` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_math_window.py` | 36 | 0 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_math` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_measurement_window.py` | 96 | 2 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_measurement` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_mixed_window.py` | 177 | 2 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_mixed` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_page_layout.py` | 117 | 0 | `dpo4desk/ui/pages/logger.py` | ADAPT | in progress — page layout rebuilt without the legacy chain | Preserve page indices/layout constants without the legacy chain. |
| `dpo4000_utils/gui_qt/logger_profiles_window.py` | 445 | 2 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_profiles` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_recovery_window.py` | 272 | 4 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_recovery` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_report_review_window.py` | 95 | 1 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_report` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_report_window.py` | 473 | 3 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_report` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_retention_window.py` | 213 | 2 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_retention` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_rotation_window.py` | 135 | 3 | `dpo4desk/ui/pages/logger.py` | REBUILD | not started | Legacy logger `logger_rotation` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/logger_window.py` | 321 | 4 | `dpo4desk/ui/pages/logger.py` | REBUILD | in progress — waveform/measurement/mixed logging and output formats migrated | Legacy logger `logger` behavior; preserve in the logger page/panels. |
| `dpo4000_utils/gui_qt/main_window.py` | 942 | 7 | `dpo4desk/ui/shell.py` | REBUILD | in progress — composition shell, backend worker, trigger/horizontal, file, settings-save/restore and status log page migrated; feature parity pending | Behavior reference for shell and widgets; do not retain the inheritance chain. |
| `dpo4000_utils/gui_qt/measurement_window.py` | 273 | 1 | `dpo4desk/ui/pages/measurement.py` | REBUILD | in progress — MEAS1..MEAS8 table, apply, value read and disable migrated | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/milestone_a_window.py` | 263 | 2 | `dpo4desk/ui/shell.py` | REBUILD | not started | Legacy A-feature composition; use as feature reference. |
| `dpo4000_utils/gui_qt/preview_actions_window.py` | 493 | 1 | `dpo4desk/ui/pages/file.py` | REBUILD | in progress — PNG/CSV/settings save and confirmed settings restore migrated | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/preview_window.py` | 45 | 0 | `dpo4desk/ui/pages/file.py` | REBUILD | in progress — file output paths and preview-adjacent file actions migrated | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/production_hardening_window.py` | 776 | 5 | `dpo4desk/ui/shell.py` | REBUILD | not started | Legacy release-hardening features; use as feature reference. |
| `dpo4000_utils/gui_qt/runner.py` | 55 | 0 | `dpo4desk/app.py` | PORT | in progress — new app entry point exists | Keep CLI/startup flags, but construct the backend and new shell. |
| `dpo4000_utils/gui_qt/scope_worker.py` | 341 | 2 | `dpo4desk/ui/workers/scope_worker.py` | ADAPT | in progress — new backend task runner exists; persistent-session parity remains | Remove `DPO4054` and raw callback; execute backend operations on the worker thread. |
| `dpo4000_utils/gui_qt/stable_window.py` | 149 | 2 | `dpo4desk/ui/shell.py` | REBUILD | not started | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/startup_debug.py` | 169 | 0 | `dpo4desk/ui/startup_debug.py` | PORT | not started | Diagnostics are GUI-owned; preserve the startup-check flag. |
| `dpo4000_utils/gui_qt/titlebar_tabs_window.py` | 311 | 0 | `dpo4desk/ui/shell.py` | REBUILD | not started | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |
| `dpo4000_utils/gui_qt/ui_polish_window.py` | 278 | 1 | `dpo4desk/ui/pages/file.py` | REBUILD | in progress — settings save/restore migrated; factory-default restore deferred pending safety review | Legacy UI polish; use as feature reference. |
| `dpo4000_utils/gui_qt/ui_practice_window.py` | 517 | 0 | `dpo4desk/ui/shell.py` | REBUILD | not started | Legacy shell/feature behavior; use as reference while rebuilding the composition UI. |

## Driver module disposition

| Driver module | LOC | Current GUI use | Disposition |
|---|---:|---|---|
| `automation/` | 2649 | A1–A12 orchestration; imported by many GUI windows | PORTED to `dpo4desk/workflows/automation/`; automation GUI page remains pending. |
| `logger/` | 2931 | L1–L14 logging, buffering, retention, health, reports | PORTED to `dpo4desk/workflows/logger/`; logger GUI page remains pending. |
| `recipe.py` | 1040 | A15 recipe model and sequencer | PORTED to `dpo4desk/workflows/recipe.py`; GUI page pending. |
| `rules.py` | 547 | A16 rule engine | PORTED to `dpo4desk/workflows/rules.py` (pure rules engine). |
| `evidence.py` | 802 | A18 evidence bundles | PORTED to `dpo4desk/workflows/evidence.py`; GUI page pending. |
| `trend.py` | 290 | A20 measurement trend model | PORTED to `dpo4desk/workflows/trend.py` (pure model) and used by the migrated Trend page. |
| `scientific_export.py` | 737 | A21 scientific export/import | PORTED to `dpo4desk/workflows/scientific_export.py`; used by the migrated Export page. |
| `live_stream.py` | 557 | A22 live waveform scheduling | PORTED to `dpo4desk/workflows/live_stream.py`; backend supplies data. |
| `acquisition_context.py` | 112 | A21/evidence export context | PORTED to `dpo4desk/workflows/acquisition_context.py`; uses backend readbacks. |
| `baseline_capture.py`, `baseline_compare.py` | 715 | Baseline/regression workflows; inspect reachability | INSPECT, then port if the composed GUI exposes these operations. |
| `control.py` | 1350 | Models, validators and SCPI builders | SPLIT: presentation models/validators to `dpo4desk/models/`; SCPI builders stay in driver and are wrapped by the adapter. |
| `bus.py` | 418 | BusConfig model and SCPI builders | SPLIT: GUI DTO to `dpo4desk/models/`; SCPI stays in driver. |
| `settings.py` | 469 | Setup save/load/apply | STAY in driver; adapter exposes safe setup read/save/restore operations. |
| `waveform.py` | 949 | Waveform transfer and `WaveformData` | STAY in driver; adapter returns a `dpo4desk` waveform DTO. |
| `hardcopy.py` | 349 | Screen capture and image save | STAY in driver; adapter returns PNG bytes or saved path/result. |
| `connection.py` | 320 | VISA resource listing/connecting/session policy | STAY in driver; adapter exposes resource listing, resource building and connection. |
| `instrument.py` | 104 | `DPO4000Scope`/`DPO4054` classes | STAY in driver; only adapter constructs/uses it. |
| `session.py` | 58 | Context-managed scope session | STAY in driver; GUI lifecycle is backend-owned. |
| `errors.py` | 115 | Transport/error classification and notes | STAY in driver; adapter maps to stable `dpo4desk.backend.errors` types. |
| `scope_snapshot.py` | 408 | Setup snapshot read/write | STAY in driver; adapter exposes typed snapshot operations. |
| `reference.py` | 226 | REF1–REF4 configuration | STAY in driver; adapter exposes configuration/readback. |
| `channels.py` | 48 | Channel validation | STAY in driver; adapter validates and returns channel DTOs. |
| `trigger.py` | 149 | Trigger helpers | STAY in driver; adapter exposes trigger operations. |
| `gui/config.py`, `gui/preferences.py` | 194 | GUI output naming and preferences | PORT to `dpo4desk/config.py` and `dpo4desk/preferences.py`; change the settings namespace. |

## Assets

| Source asset | Target | Disposition |
|---|---|---|
| `dpo4000_utils/gui/dpo_scope_icon.ico` | `dpo4desk/ui/assets/dpo_scope_icon.ico` | PORT with DPO4Desk metadata. |
| `dpo4000_utils/gui_qt/theme.qss` | `dpo4desk/ui/assets/theme.qss` | PORT; include in wheel package data. |

## Test inventory

The source tests are seed behavior specifications. They are migrated alongside the feature slice that exercises them; driver-only tests remain in the driver repository. The complete set of test files that reference `gui_qt` is recorded below so no GUI behavior is lost by filename omission.

| Source test file | Disposition |
|---|---|
| `tests/test_a14_trigger_gui_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a15_integration.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a15_recipe_gui_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a16_rule_gui_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a18_evidence_gui_behavior.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a18_evidence_gui_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a20_trend_controls.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a20_trend_gui_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a21_scientific_export_gui_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a22_live_stream_gui_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a22_live_stream_gui_heartbeat.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a22_live_stream_safety.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a22_offline_scope_behaviour.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_a25_job_runner_hardening.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_async_scope_action_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_burst.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_conditional_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_conditional_stale_fix.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_driver_boundary_a2.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_measurement_logging.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_profiles.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_profiles_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_recovery.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_recovery_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_reporting.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_reporting_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_retention.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_retention_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_run_limits.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_run_limits_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_trigger_bundle.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_automation_waveform_logging.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_build_scripts_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_config.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_driver_boundary.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_legacy_api_boundary.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_preferences.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_automation_preview_settings.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_bus_runtime.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_channel_config_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_collapsible_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_composition_architecture.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_composition_runtime.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_parameter_refresh_runtime.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_post_idn_lazy_build.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_preview_actions_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_runtime_smoke.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_settings_layout_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_startup_debug_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_gui_qt_status_bar_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_keep_session_runtime.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_health.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_health_static_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_l1.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_l2.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_profiles.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_recovery_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_recovery_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_reporting_review.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_logger_reporting_static.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_milestone_a_runtime_contract.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_persistent_scope_stress.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_reference_gui_runtime.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_regression_fake_io_latency.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_regression_fault_latency.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_regression_gui_responsiveness.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_ui_polish_metadata.py` | REFERENCE/PORT with its feature slice. |
| `tests/test_ui_polish_runtime.py` | REFERENCE/PORT with its feature slice. |

## Inventory rules

- `REBUILD` does not mean feature deletion. It means the historical inheritance shim is not copied and the behavior must be covered by tests in the new composition UI.
- Any file not yet mapped to an exact target page is a slice-planning item, not permission to drop it.
- No hardware evidence is created by this inventory or by simulator/mock tests.
