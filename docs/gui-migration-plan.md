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
- Move GUI preferences and output-path configuration.
- Move the PySide6 theme, startup diagnostics and top-level composition shell.
- Move page layout, navigation and common presentation services.
- Replace legacy package names and window titles with DPO4Desk branding.
- Add Qt offscreen smoke tests.

### Stage 2 — Extract connection and acquisition vertical slice
- Implement a fake backend with deterministic identity, image and waveform data.
- Route connection, identity, screen capture and waveform acquisition through
  the backend contract.
- Remove direct driver/session imports from widgets and page controllers.
- Preserve timeout, cancellation, worker-thread and disconnect semantics.
- Add adapter contract tests against mocked public driver objects.

### Stage 3 — Migrate remaining existing GUI capabilities
- Channel configuration and labels.
- Measurements and trigger configuration.
- Acquisition controls and waveform display.
- Automation and recipe workflows.
- Logger, retention, recovery and report review.
- Scientific export, trend and evidence pages.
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

## Initial implementation notes

The first commit is intentionally a small scaffold. It does not yet contain the
legacy full GUI. The driver adapter uses the driver's documented/public
`query_identity()`, `read_screen_png()` and `read_channel_waveform_data()`
methods; the waveform point limit is passed as `point_count`. This adapter
must still be exercised with mocked driver instances before it is considered
production-ready.
