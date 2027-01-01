# DPO4Desk

Standalone PySide6 desktop application for Tektronix DPO4000-family oscilloscopes.

This repository is the GUI application extracted from
[ami3go/Tektronix_DPO4000_utils](https://github.com/ami3go/Tektronix_DPO4000_utils).
The instrument driver remains independently maintained in that repository and
is consumed through its public Python API.

## Screenshots

All images below were rendered offscreen from the built-in **simulator backend**
(`dpo4desk --simulator`). They show simulated data, not a physical instrument or a
physical measurement. Regenerate them with `python scripts/capture_screenshots.py`.

![Connection page with the simulator connected and a simulated screen capture](docs/screenshots/01-connection.png)

*Connection: resource selection, identity and capabilities, and the screen-capture preview
(the gradient is the simulator's synthetic image).*

![Acquisition page with run controls, setup and a simulated CH1 waveform](docs/screenshots/02-acquisition.png)

*Acquisition: run/stop/single controls, acquisition setup and a decimated waveform plot.*

![Channels page with labels, channel configuration and math configuration](docs/screenshots/03-channels.png)

*Channels: labels, per-channel configuration and MATH configuration.*

![Live View page streaming a simulated CH1 waveform](docs/screenshots/04-live-view.png)

*Live View: multi-channel streaming with decimation, pause/resume and per-frame statistics.*

## Architecture

- **DPO4Desk** owns presentation, user workflows, visualization, preferences,
  local reporting and GUI lifecycle.
- **dpo4000-utils** owns instrument communication, SCPI semantics, acquisition
  primitives, hardware capabilities, session management and hardware safety.
- **Adapter boundary** translates the driver's public API into GUI-facing
  application services. GUI widgets must not open VISA resources or issue raw
  SCPI commands directly.

The extracted backend contract is defined in `dpo4desk.backend.protocol`.
`TektronixDriverBackend` is the only production module allowed to import
`dpo4000_utils`; `SimulatorBackend` implements the same contract without VISA,
network access or hardware.

## Migration status

The GUI was extracted from the driver repository (final migration report:
[`docs/migration/final-report.md`](docs/migration/final-report.md)). The
driver repository is not modified by this project; migration documents record
the driver revision they were written against, not the current pin.

Implemented in the current scaffold:

- typed backend models, errors and an expanded `ScopeBackend` contract;
- deterministic simulator with reproducible identity, waveform and PNG data;
- real adapter with lazy driver imports, error mapping and lifecycle cleanup;
- contract tests run against both the simulator and a mocked driver;
- AST-based import-boundary test;
- DPO4Desk-scoped preferences with read-only migration from the previous
  DPO4000Utils file and framework-neutral output-path helpers;
- initial composed GUI shell with a backend-backed Connection page
  (resource listing, Ethernet resource building, connect/disconnect, identity,
  capabilities, preferences and screen capture preview);
- Acquisition page with run/stop/single/continuous/force controls, acquisition
  mode/average-count/record-length setup, state readback, waveform read and a
  decimated waveform plot;
- Channels page with CH1..CH4 labels, per-channel display/scale/position/
  offset/coupling/bandwidth/invert/probe-gain configuration, and MATH
  display/expression/scale/position configuration;
- Measurement page with a MEAS1..MEAS8 slot table, configure/readback/value
  read/disable-slot/disable-all actions;
- Trigger page with trigger-state readback, edge-trigger configuration and
  horizontal-position read/set/nudge/center actions;
- Display page with intensity, persistence and screen-message read/apply/clear
  actions;
- File page with PNG capture, waveform-CSV export, scope-settings save and
  confirmed validated settings restore;
- Trend page with bounded multi-series measurement polling, backpressure,
  spike-preserving decimation, freeze/clear and optional CSV logging;
- GUI-owned workflow package containing the trend model, the A16 rules engine,
  A5 measurement logging, acquisition context, the A15 recipe sequencer, the
  A18 evidence bundle, the A21 scientific export/import implementation and the
  ported automation/logger model layers;
- Export page for enabled-channel NPZ/DPOZ scientific export with optional
  acquisition context;
- Recipe page with JSON load/save, backend-target execution, step table and
  pause/resume/cancel controls;
- Evidence page that captures screen PNG, waveforms and scope setup into a
  hash-verified evidence bundle (SHA-256 integrity manifest; no cryptographic signature) for the latest recipe result;
- Automation page with periodic scope-image capture, run limits, full-record
  waveform CSV logging, conditional-capture polling and finite burst capture;
- Logger page with waveform/measurement/mixed records, CSV/DPO4LOG output
  formats and runtime counters;
- Live View page with multi-channel streaming, decimation, pause/resume and
  per-frame status;
- Log page collecting application status messages from every composed page;
- packaged dark theme stylesheet applied by the composed shell;
- serialized backend worker with queued-task cancellation and shutdown-suppressed
  callbacks;
- a driver-extra compatibility test that validates the installed driver's public
  API surface used by the adapter.

The waveform DTO preserves raw sample arrays so export/evidence/logger
workflows can remain lossless.

Not yet migrated:

- additional automation modes (triggered, profiles, retention and reporting)
  and logger profile/retention/reporting UI;
- physical HIL qualification (hosted CI runs on every push; simulator and CI
  results are not hardware evidence).

`REBUILD` entries in
[`docs/migration/feature-inventory.md`](docs/migration/feature-inventory.md)
mean the historical inheritance window is not copied; its behavior must be
covered by tests in the new composition UI. See the
[`ADR`](docs/migration/decisions/0001-gui-extraction-boundaries.md) for the
ownership and legacy-chain decisions, and the
[`migration report`](docs/migration/final-report.md) for the final verification
evidence and remaining follow-ups.

## Installation

DPO4Desk requires Python 3.10+. The driver is a separately versioned
dependency and is **not** installed by default, so a plain install runs in
`--simulator` mode only:

```bash
python -m pip install .            # GUI only (simulator mode)
python -m pip install ".[driver]"  # GUI + pinned dpo4000-utils for real instruments
dpo4desk --simulator               # no VISA, network or hardware
dpo4desk                           # real instrument via the driver
```

The `driver` extra pins an exact `dpo4000-utils` commit from GitHub, so it
cannot be published to PyPI as-is; releases are distributed from GitHub.
Real-instrument use has not been physically qualified yet (see
[CHANGELOG.md](CHANGELOG.md)). It issues instrument-changing commands
(acquisition, channel, trigger and display setup, settings restore), so use it
only on a bench you control.

## License

GPL-3.0-only. Copyright (C) 2026 Aleksandr Chasnyk. See [LICENSE](LICENSE).

## Development

A Python 3.10+ environment with the project and development extras is enough
for offline development:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest -q
ruff check dpo4desk tests
ruff format --check dpo4desk tests
```

Mirror the Linux CI jobs (quality, wheel, driver-extra) locally, without hardware:

```bash
python scripts/local_ci.py            # throwaway venvs on this machine
python scripts/local_ci.py --docker   # clean ubuntu:24.04, same Qt system libraries as CI
```

The hosted Windows job cannot be reproduced locally, and a local pass is not hardware evidence.

Install the separately released driver only when exercising the real adapter:

```bash
python -m pip install -e ".[driver]"
```

Run the GUI without hardware using the simulator:

```bash
dpo4desk --simulator
```

For an offscreen smoke run:

```bash
QT_QPA_PLATFORM=offscreen dpo4desk --simulator --startup-check
```

Build and inspect the standalone wheel:

```bash
python -m build --wheel --outdir dist
python -m venv /tmp/dpo4desk-wheel-venv
/tmp/dpo4desk-wheel-venv/bin/python -m pip install dist/*.whl
QT_QPA_PLATFORM=offscreen /tmp/dpo4desk-wheel-venv/bin/python -m dpo4desk.app --simulator --startup-check
```

The CI workflow in `.github/workflows/ci.yml` runs the Linux 3.10–3.12 quality
matrix, a Windows 3.12 test/smoke job, a clean wheel-install job and a job that
installs the pinned driver extra and runs the offline suite. Hosted results are
not a substitute for recording the actual CI run or physical HIL evidence.

Normal development and CI are offline and simulator/mock based. Simulator and
hosted CI results are not physical HIL evidence. Do not connect to physical
hardware without explicit operator authorization and an exclusive bench
reservation.
