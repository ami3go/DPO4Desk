# DPO4Desk contributor instructions

## Product boundary
- This repository owns the desktop GUI, presentation, preferences, GUI workflows and local UI orchestration.
- The authoritative Tektronix SCPI driver remains in https://github.com/ami3go/Tektronix_DPO4000_utils.
- GUI code must consume the driver's supported public Python API through dpo4desk.backend.
- Never open VISA resources, issue SCPI commands, or access PyVISA handles from widgets, pages, view models or GUI worker code.
- Do not copy driver implementations into this repository.

## Hardware safety
- Normal development and CI are offline and simulator/mock based.
- Never connect to physical hardware, dispatch a self-hosted HIL workflow, or claim physical qualification without explicit operator authorization and an exclusive bench reservation.
- Do not expose arbitrary SCPI, raw PyVISA handles, unsafe reset/restore operations, or unrestricted driver objects to UI plugins or remote AI tools.
- Simulation and hosted CI are not physical HIL evidence.

## Migration policy
- Preserve existing user-visible GUI capabilities while extracting them.
- Keep the GUI installable independently from the driver; declare the driver as a separately versioned dependency.
- Keep imports of the driver confined to the backend adapter package.
- Keep the package directory at repository root; do not introduce a src/ layout.
- Add contract tests for the GUI/backend boundary and adapter tests with fake driver objects.
- Migrate one vertical slice at a time; do not remove functionality from the source repository until the extracted application is verified and released.

## Verification
- Run Ruff and the complete offline pytest suite.
- Run Qt smoke tests with QT_QPA_PLATFORM=offscreen.
- Never mark hardware qualification complete from mocks or simulation.
