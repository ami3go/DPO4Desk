# DPO4Desk GUI extraction plan

## Source and target

- Source: [ami3go/Tektronix_DPO4000_utils](https://github.com/ami3go/Tektronix_DPO4000_utils)
- Target: [ami3go/DPO4Desk](https://github.com/ami3go/DPO4Desk)
- Source GUI implementation: `dpo4000_utils/gui` and `dpo4000_utils/gui_qt`
- Target application package: `dpo4desk`
- Driver distribution: `dpo4000-utils`

## Non-negotiable architecture

The GUI repository owns presentation and user workflows. The driver repository
continues to own all instrument communication, SCPI command construction,
VISA resource/session lifecycle, instrument capability handling, and hardware
safety policy.

The GUI must not import PyVISA, create VISA resource managers, issue raw SCPI,
or access the driver's underlying transport object. All instrument actions must
be expressed through a GUI-facing application backend contract in
`dpo4desk.backend`. The concrete adapter is the only layer allowed to import
the driver package.

## Migration stages

### Stage 0 — Repository and boundary foundation
- [x] Initialize the standalone package and console entry point.
- [x] Establish the `ScopeBackend` protocol.
- [x] Add a lazy adapter for the driver's public `DPO4000Scope` API.
- [x] Pin the initial optional driver dependency to a known source commit.
- [x] Add contributor and hardware-safety rules.
- [ ] Verify package installation and tests on hosted CI.

### Stage 1 — Extract UI shell and shared GUI-only utilities
- [x] Move GUI preferences and output-path configuration.
- [ ] Move the PySide6 theme, startup diagnostics and top-level composition shell.
  (Initial composition shell exists; theme and startup diagnostics remain.)
- [ ] Move page layout, navigation and common presentation services.
  (Initial page navigation exists; remaining presentation services remain.)
- [x] Replace legacy package names and window titles with DPO4Desk branding.
- [x] Add Qt offscreen smoke tests.

### Stage 2 — Extract connection and acquisition vertical slice
- [x] Implement a fake backend with deterministic identity, image and waveform data.
- [x] Route connection, identity and screen capture through the backend contract.
- [x] Route acquisition control/state and waveform acquisition display through the
  backend contract.
- [x] Remove direct driver/session imports from migrated widgets and page controllers.
- [x] Preserve timeout, cancellation, worker-thread and disconnect semantics.
  (The backend owns the persistent session, the dedicated runner serializes work
  and supports queued-task cancellation and shutdown callback suppression.)
- [x] Add adapter contract tests against mocked public driver objects.
- [x] Add a driver-extra compatibility test for the real installed driver's
  public API surface.

### Stage 3 — Migrate remaining existing GUI capabilities
- [x] Channel configuration and labels.
- [x] MATH channel configuration.
- [x] Measurement configuration and value readback.
- [x] Trigger state/edge-configuration and horizontal-position controls.
- [x] Acquisition run/stop/single/continuous/force and waveform display.
- [x] Acquisition mode/average-count/record-length setup controls.
- [x] Display intensity, persistence and screen-message settings.
- [x] Screenshot/CSV output and scope-settings save/validated restore.
- [ ] Factory-default setup restore (deferred pending safety review).
- [x] A15 recipe workflow.
- [x] A18 evidence-bundle workflow.
- [x] Automation workflows.
- [x] Logger, retention, recovery and report workflows.
- [x] Automation page for periodic scope-image capture and run limits.
- [x] Logger page for waveform/measurement/mixed records and output formats.
- [x] A22 live-stream workflow and Live View page.
- [x] Log page with status-message fan-out.
- [x] Conditional-capture polling with configurable match/cooldown and image/CSV artifacts.
- [x] Finite burst capture with cancel support and image/CSV artifacts.
- [ ] Triggered and profile/retention/reporting UI.
- [x] Measurement trend model and GUI page.
- [x] A16 rules engine and A21 scientific export/import workflows ported.
- [x] Scientific export page and acquisition-context metadata.
- [x] Recipe GUI page with backend-target execution and step progress.
- [x] Evidence GUI page for the latest recipe result.
- Preserve feature parity; no silent feature deletion.

### Stage 4 — Packaging and distribution
- Linux and Windows installation instructions.
- PyInstaller builds and smoke tests.
- Version compatibility policy for the separately released driver.
- Application icon, metadata, changelog and release workflow.

### Stage 5 — Qualification
- Complete offline unit, contract, UI and packaging CI.
- Review all backend calls for safe API use and cancellation/cleanup.
- Run physical HIL only after explicit operator authorization and exclusive
  instrument reservation. Physical qualification is a separate evidence gate.

## Migration rules

1. Preserve the source GUI until the extracted application has feature parity
   and has been independently verified.
2. Do not copy driver implementation modules into this repository.
3. Do not let GUI code reach into private driver state or a raw VISA session.
4. Keep driver dependency versions explicit and test compatibility before
   widening the supported version range.
5. Every extracted vertical slice must include tests and user-facing
   documentation.
6. Simulators, mocks and hosted CI never count as physical HIL evidence.

## Current progress (2026-12-18)

- [x] Feature inventory for every source GUI Python file and consumed driver module
  is recorded in [`docs/migration/feature-inventory.md`](migration/feature-inventory.md).
- [x] Architecture decisions for workflow ownership, legacy-chain handling and the
  driver import allowlist are recorded in
  [`docs/migration/decisions/0001-gui-extraction-boundaries.md`](migration/decisions/0001-gui-extraction-boundaries.md).
- [x] Typed backend models, application-facing errors, capability declarations and an
  expanded `ScopeBackend` contract are implemented.
- [x] `SimulatorBackend` provides deterministic identity, waveform, PNG and fault
  injection data without VISA or network access.
- [x] `TektronixDriverBackend` translates the public driver API, maps driver errors
  and cleans up partial connections. Driver imports remain lazy and confined to the
  adapter module.
- [x] Contract tests, adapter tests with a fake driver and the AST-based import
  boundary test pass locally.
- [x] The initial composition shell and a backend-backed Connection page are
  implemented. Remaining pages are explicit placeholders.
- [x] DPO4Desk preferences and output-path helpers are ported, and the connection
  page applies/persists connection preferences through the new namespace.
- [x] The Acquisition page supports run/stop/single/continuous/force,
  mode/average-count/record-length setup, state readback, channel/point
  selection and a bounded waveform plot.
- [x] The Channels page supports CH1..CH4 labels, per-channel configuration and
  MATH configuration.
- [x] The Measurement page supports MEAS1..MEAS8 read/apply/value/disable
  operations.
- [x] The Trigger page supports trigger-state readback, edge-trigger
  configuration and horizontal-position controls.
- [x] The Display page supports intensity, persistence and screen-message
  settings.
- [x] The File page supports PNG, waveform CSV, settings save and confirmed
  validated settings restore.
- [x] The backend wraps the driver's public file/settings APIs and the AST
  boundary guard still confines driver imports to the adapter.
- [x] The A20 trend model and measurement-logging helper are ported into the
  GUI-owned `dpo4desk.workflows` package, and the Trend page uses the backend
  contract without direct driver imports.
- [x] The A16 rules engine and A21 scientific export/import workflow are ported
  into `dpo4desk.workflows`; the waveform DTO now preserves raw sample arrays for
  lossless future export/evidence/logger work.
- [x] The Export page captures enabled channels through `read_enabled_waveforms`
  and writes NPZ/DPOZ with optional acquisition-context metadata.
- [x] The A15 recipe sequencer and A18 evidence-bundle workflow are ported into
  `dpo4desk.workflows` with the pure model tests.
- [x] The Recipe page runs JSON recipes through `BackendRecipeTarget`, shows
  step progress and supports pause/resume/cancel.
- [x] The Evidence page captures screen/waveform/setup evidence for the latest
  recipe result through the ported A18 bundle workflow.
- [x] The A1–A12 automation and L1–L14 logger workflows are ported with their
  model/format tests.
- [x] The Automation page captures periodic images with run limits, saves
  full-record waveform CSV files, polls conditional-capture rules and runs
  finite burst captures; the Logger page runs waveform/measurement/mixed
  sessions with CSV/DPO4LOG output.
- [x] The A22 live-stream workflow and Live View page stream selected channels
  through the backend with decimation and scheduler state.
- [x] The Log page collects status messages from every composed page.
- [x] The backend worker serializes operations, supports queued-task cancellation
  and suppresses callbacks after shutdown; disconnect cleanup remains per-page.
- [ ] Triggered and profile/retention/reporting UI remain pending.
- [x] The standalone wheel packages all modules and the theme asset; CI is
  configured for Linux, Windows, clean-wheel install and the driver extra.
- [ ] Hosted CI run evidence and physical HIL remain open.

The adapter uses the driver's documented/public `query_identity()`,
`read_screen_png()` and `read_channel_waveform_data()` methods; the waveform
point limit is passed as `point_count`. Mocked-driver tests now exercise the
adapter, but no physical instrument has been accessed.
