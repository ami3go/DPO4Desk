# DPO4Desk GUI/driver separation — migration report

- **Date:** 2026-12-18
- **Target branch:** `feature/extract-gui-from-driver`
- **Driver source revision:** `325496a1da130b05075b3e5c85b27a9346cebf95`
- **Scope:** extract the DPO4Desk GUI and GUI-owned workflow layer from
  `Tektronix_DPO4000_utils` while keeping the driver independently installable.

## Result

The driver boundary is now enforced in code, not just by convention:

- `dpo4desk.backend.ScopeBackend` is the typed GUI-facing contract.
- `SimulatorBackend` implements the contract without VISA, network or hardware.
- `TektronixDriverBackend` is the only production module allowed to import
  `dpo4000_utils`; imports are lazy and adapter errors are translated into
  `dpo4desk.backend.errors`.
- The composed PySide6 shell receives a backend instance and all pages use the
  adapter contract.
- The `dpo4desk.workflows` package owns the migrated GUI-facing workflow layer:
  trend, rules, measurement logging, acquisition context, recipe, evidence,
  scientific export, automation, logger and live-stream logic.
- Packaging and offline CI are independent of physical hardware.

## Migrated composed GUI pages

Connection, Acquisition, Channels, Measurement, Trigger, File, Display, Trend,
Export, Recipe, Evidence, Automation, Logger, Live View and Log.

The composition shell has no placeholder pages; the shell regression test
asserts the complete page list and the absence of "Not yet migrated" labels.

## Migrated workflow layers

- Trend model and decimation.
- A16 rules engine.
- A5 measurement logging.
- A21 scientific export/import and acquisition context.
- A15 recipe model/sequencer plus the backend recipe target.
- A18 evidence bundles.
- A1–A12 automation models/services: artifacts, bundles, burst, conditional,
  limits, periodic, profiles, recovery, reporting, retention, triggered and
  waveform logging.
- L1–L14 logger models/services: buffering, CSV/BUS streams, DPO4LOG, health,
  profiles, producer, reporting, retention, rotation, output and sync.
- A22 live-stream configuration, engine, decimation and backend capture.

## Verification evidence

The following checks were run against the final working tree:

- `ruff check dpo4desk tests` — all checks passed.
- `ruff format --check dpo4desk tests` — 168 files formatted.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` —
  359 passed, 1 skipped (optional driver not installed).
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m dpo4desk.app --simulator --startup-check`
  — exit 0.
- Driver-extra environment with the pinned driver installed:
  - full offline suite — 361 passed;
  - real-driver API compatibility test — passed;
  - simulator smoke — exit 0.
- Wheel build — `dpo4desk-0.1.0-py3-none-any.whl`, 83 files, required theme,
  page, workflow and worker modules present.
- Clean wheel environment — wheel installed and simulator smoke exited 0.
- Import-boundary tests — no driver or VISA imports outside
  `dpo4desk/backend/driver.py`.

The CI workflow is configured for the Linux 3.10–3.12 quality matrix, a Windows
3.12 test/smoke job, a clean-wheel install job and a driver-extra job that runs
the compatibility test and full suite. Hosted results have not been observed in
this offline environment.

## Remaining follow-ups

These are product-parity or external-qualification items rather than driver
boundary changes:

- Composed UI panels for triggered-image, automation
  profiles/retention/reporting and logger profile/retention/reporting workflows.
  Their workflow/service layers are ported and tested; the dedicated legacy
  windows are not rebuilt.
- Conditional capture and finite burst capture now have Automation page
  controls; their artifacts, cancellation and state behavior are covered by
  page tests.
- Hosted CI run evidence, including the configured Windows job.
- Physical HIL qualification. This requires explicit operator authorization and
  an exclusive bench reservation; simulator and CI evidence must not be treated
  as hardware qualification.
