# DPO4Desk

Standalone PySide6 desktop application for Tektronix DPO4000-family oscilloscopes.

This repository is the GUI application extracted from
[ami3go/Tektronix_DPO4000_utils](https://github.com/ami3go/Tektronix_DPO4000_utils).
The instrument driver remains independently maintained in that repository and
is consumed through its public Python API.

## Architecture

- **DPO4Desk** owns presentation, user workflows, visualization, preferences,
  local reporting and GUI lifecycle.
- **dpo4000-utils** owns instrument communication, SCPI semantics, acquisition
  primitives, hardware capabilities, session management and hardware safety.
- **Adapter boundary** translates the driver's public API into GUI-facing
  application services. GUI widgets must not open VISA resources or issue raw
  SCPI commands directly.

## Migration status

The repository has been initialized for the GUI extraction. The migration is
being performed incrementally on a feature branch; the driver repository is
not modified by this project.

The first migration stage will preserve the existing PySide6 interface and
feature set, then establish a standalone install/build/test workflow. No
physical instrument qualification is implied by source migration or simulated
tests.

## Development

The final development setup and supported Python versions will be documented
with the first executable migration milestone.
