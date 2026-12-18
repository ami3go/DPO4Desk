# ADR 0001 — GUI/driver extraction boundaries

- **Status:** Accepted for implementation on `feature/extract-gui-from-driver`
- **Date:** 2026-12-18
- **Source baseline:** `ami3go/Tektronix_DPO4000_utils` at
  `325496a1da130b05075b3e5c85b27a9346cebf95`

## Context

The source driver repository contains both the instrument driver and the
PySide6 desktop application. The desktop application imports driver internals
from 55 of its 70 GUI modules and passes the concrete `DPO4000Scope` object
through worker callbacks. The production window is a shallow `QMainWindow`, but
its embedded compatibility surface inherits through a 52-class legacy window
chain that reaches every historical feature page.

The target rules are stricter than the source architecture:

- Only `dpo4desk/backend/driver.py` may import `dpo4000_utils`.
- GUI code may not receive a raw driver object or VISA session.
- The driver remains independently maintained and is not modified by this
  project.
- No hardware access is required for development or CI.

The application workflows (`automation`, `logger`, `recipe`, `rules`,
`evidence`, `trend`, `scientific_export`, `live_stream`, baselines) also live
in the driver today and are used by the driver's headless tools. The target
migration plan assigns GUI-facing workflows to DPO4Desk, so ownership must be
made explicit before code is moved.

## Decisions

### 1. Workflow ownership

DPO4Desk owns the GUI-facing forms of the application workflows listed above.
They will be ported into `dpo4desk` and refactored to depend on backend
protocols and GUI-facing models, not on the driver package.

The driver's existing headless workflow implementations remain intact. This
temporarily duplicates workflow logic between the repositories. That is
accepted as an explicit cost of independent release cycles. A future shared
workflow package or a driver public-API promotion can be proposed separately;
it is not part of this extraction.

Driver-owned responsibilities remain instrument communication, SCPI command
construction, VISA/session lifecycle, waveform/hardcopy/settings transfer
primitives, hardware capability detection and hardware safety policy.

### 2. GUI shell strategy

The extracted GUI will be rebuilt from the composition layer rather than by
copying the 52-class legacy inheritance chain. Composition pages, controllers,
widgets and behavior tests are the source material. The legacy chain is a
behavioral reference only.

Feature parity will be demonstrated with tests and the regression matrix, not
by preserving the historical inheritance hierarchy. A limited compatibility
adapter may be introduced only if it can be kept behind the backend boundary;
it must not import driver modules.

### 3. Driver coupling allowlist

`dpo4desk/backend/driver.py` is the only production module that may import
`dpo4000_utils`. Tests may mock or inspect driver objects, but GUI modules,
models, workers and workflows may not import the driver package, PyVISA or SCPI
helpers.

The allowlist is enforced by an AST-based test. It may shrink, not grow, as the
migration proceeds.

### 4. Simulation and verification

A deterministic simulator implements the same backend protocols as the real
adapter. Contract tests run against both the simulator and a mocked driver
object. Hosted CI and local development remain offline. Physical HIL is a
separate qualification gate and is not implied by any simulator or CI result.

## Consequences

- The extraction is larger than a file copy because widgets and workflows must
  call backend services instead of the concrete scope.
- The target application has no dependency on driver-internal GUI, workflow or
  settings modules.
- Some workflow logic is duplicated with the driver until a shared-package
  proposal is accepted.
- The legacy window chain is not a migration target; its behavior must be
  covered by tests as pages are ported.
