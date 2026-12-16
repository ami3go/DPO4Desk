# DPO4Desk GUI Extraction — Autonomous Migration Runbook (30B Local LLM)

**Target:** ami3go/DPO4Desk  
**Source:** ami3go/Tektronix_DPO4000_utils  
**Branch:** feature/extract-gui-from-driver  
**PR:** #1 (keep draft; do not merge without explicit maintainer approval)  
**Application/package:** dpo4desk

This is an execution contract for a capable local coding agent with repository, shell, Python and GitHub Actions access. Execute phases in order. Stop at failed gates. Preserve evidence. Correctness and traceability take priority over speed.

## 0. Mission and safety boundaries

Extract the complete working PySide6 GUI into a standalone repository while preserving existing user-visible behavior.

### Required end state
1. DPO4Desk installs independently as package dpo4desk.
2. GUI starts with no instrument connected.
3. Deterministic simulator exercises the GUI without VISA, scope or network hardware.
4. Real Tektronix backend uses the published dpo4000-utils API.
5. GUI contains no direct VISA session creation or raw SCPI transport.
6. Every discovered GUI feature is migrated, explicitly retired with approval, or recorded as blocked with evidence.
7. CI passes on the supported OS/Python matrix.
8. Source driver repository remains intact until parity and standalone acceptance are approved.
9. Physical HIL evidence is separate from software-only evidence.

### Prohibitions
- Do not merge PR #1, delete branches, rewrite shared history, or change repository visibility.
- Do not modify the source repository unless separately authorized.
- Do not change driver behavior to simplify the GUI migration. Driver API gaps require a separate proposal/PR.
- Do not bypass tests, weaken assertions, or remove functionality to obtain green CI.
- Do not connect to a real instrument, run physical HIL, alter instrument state, or send SCPI without explicit operator authorization and approved bench procedure.
- Never commit credentials, secrets, or private instrument resource strings.
- Keep package directory at repository root; do not introduce a src/ layout.
- Never claim a test passed unless it was actually executed and evidence retained.

If a task conflicts with these rules, stop and report the conflict.

## 1. Agent operating protocol

### 1.1 Start-of-run inventory
Before editing:
1. Record UTC timestamp, branch, HEAD SHA, clean/dirty status and remotes.
2. Confirm working tree is clean. Do not overwrite or discard user changes.
3. Fetch latest target main and migration branch. Never force-push.
4. Read AGENTS.md, README.md, pyproject.toml, migration plan, CI workflow, backend protocol, adapter, app entry point and tests.
5. Inspect PR #1, review comments, checks and changed-file list.
6. Inspect source GUI tree at a pinned source commit; record the SHA.
7. Inventory modules, resources, imports, entry points and tests before moving files. Never copy a directory wholesale without understanding it.

Suggested commands:
~~~bash
git status --short --branch
git remote -v
git rev-parse HEAD
git log -8 --oneline --decorate
git fetch origin
git branch --show-current
python --version
python -m pip --version
~~~

If local network access is unavailable, inspect remote state through GitHub integration and explicitly report that local fetch/build could not be performed.

### 1.2 Work discipline
- Make small, coherent, reviewable commits.
- Before each commit run relevant tests, lint, formatting and git diff --check; inspect the full diff.
- After each commit record SHA, files, commands, exit codes and risks.
- Do not mix unrelated refactoring with migration.
- Preserve source provenance in commit messages or migration manifest.
- Prefer typed data structures and explicit adapter methods; avoid Any and dynamic probing.
- Catch expected Exception subclasses at application boundaries; do not swallow KeyboardInterrupt, SystemExit or cancellation.
- Tests must be deterministic and offline by default.

### 1.3 Evidence vocabulary
- PASS: command/test executed and succeeded; exact command and result included.
- FAIL: executed and failed; error excerpt and reproduction included.
- NOT RUN: not executed; reason included.
- BLOCKED: external dependency or authorization prevents execution.
- INSPECTED: code reviewed but not executed.

Never describe INSPECTED or NOT RUN as PASS.

## 2. Target architecture and ownership

Dependency direction:

~~~text
PySide6 presentation (views/widgets)
          |
Application services (connection, acquisition, measurement,
automation, logging, export, preferences)
          |
Backend contract (protocols + typed data models)
          |
     +----+----+
     |         |
Tektronix   Simulator
backend     backend
     |         |
dpo4000-utils deterministic fake data
~~~

Ownership:
- dpo4000-utils owns instrument communication, SCPI definitions, VISA lifecycle, instrument-specific parsing and low-level errors.
- dpo4desk owns presentation, user workflows, orchestration, view models, preferences and export.
- Backend contract owns stable boundary types; do not leak driver-specific objects into widgets.
- Widgets must not import pyvisa, instantiate ResourceManager, call VISA query/write, or construct SCPI strings.
- Only the Tektronix adapter may import the driver package.
- GUI must not branch on backend class names.

The scaffold was based on these driver APIs; re-verify against the exact pinned version before relying on them:
- DPO4000Scope(resource_name=..., auto_connect=False, timeout_ms=..., read_termination=..., write_termination=...)
- scope.connect()
- scope.disconnect()
- scope.query_identity()
- scope.read_screen_png()
- scope.read_channel_waveform_data(channel, point_count=...)

Do not assume other methods or return shapes. Inspect source and tests. If the driver API differs, adapt the GUI adapter or propose a separate driver change.

## 3. Mandatory feature inventory

Create docs/migration/feature-inventory.md before migrating modules. Search dpo4000_utils/gui, dpo4000_utils/gui_qt, assets/resources, tests, docs and packaging.

For each discovered module/feature record:
- exact source path and source commit;
- user-visible behavior and entry point;
- dependencies and driver APIs;
- status: active / legacy / experimental / unused / unknown;
- proposed target path;
- existing and required tests;
- migration state: not started / in progress / migrated / retired / blocked;
- evidence and disposition rationale.

At minimum investigate:
- Main window, menus, toolbar, navigation and lifecycle.
- Resource selection, connect/disconnect and identity.
- Acquisition controls and run/stop state.
- Channel configuration, vertical scale/position/coupling where supported.
- Timebase and horizontal position where supported.
- Trigger configuration/state where supported.
- Waveform acquisition, conversion and plotting.
- Measurements and history.
- Screenshot/hardcopy.
- Automation/sequences, progress and cancellation.
- Logging and export.
- Preferences/configuration persistence.
- Error/status reporting and reconnect.
- Dialogs, icons, images, translations, stylesheets and Qt resources.
- Compatibility adapters, legacy widgets and feature flags.

A file is not active merely because it exists. Check active entry point imports, navigation reachability, tests and docs. Do not discard dormant functionality without recording why.

**Gate 1:** Every discovered GUI-related source file has a recorded disposition. Unknown status means preserve until resolved.

## 4. Phase A — establish a reliable baseline

### A1. Diagnose current CI failure
1. Inspect .github/workflows/ci.yml.
2. Read failed run, matrix jobs, logs and annotations.
3. Reproduce in a clean virtual environment.
4. Classify dependency, packaging, lint, test or Qt platform failure.
5. Fix root cause; do not remove matrix entries or tests to get green.
6. Record cause, fix and evidence in docs/migration/ci-baseline.md.

Suggested Linux commands:
~~~bash
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
ruff check .
ruff format --check .
QT_QPA_PLATFORM=offscreen python -m pytest -q
python -m pip check
~~~

Use equivalent Windows PowerShell commands on Windows. A Linux-only pass is not cross-platform evidence.

### A2. Packaging sanity
Verify editable installation, import, documented CLI launch, driver-optional simulator use, reproducible driver pin and correct package-root imports. Test from outside the checkout.

**Gate 2:** CI baseline green, packaging checks pass, original failure explained. If logs are inaccessible, report BLOCKED; do not claim fixed.

## 5. Phase B — backend contract and simulator

### B1. Typed contract
Inspect backend/protocol.py. Add only capabilities needed by inventoried workflows. Define explicit types for:
- connection parameters, state and instrument identity;
- channel identifier/configuration;
- acquisition configuration/state;
- waveform data including x/time and y/voltage axes, units, sample interval and metadata;
- trigger configuration/state where supported;
- measurement result with value, unit, channel/source, timestamp and validity;
- screenshot/hardcopy result;
- capability declaration where models differ.

Use typed dataclasses/enums/protocols. Validate channel numbers, point counts and numeric ranges. Never fabricate missing metadata.

### B2. Errors and lifecycle
Define stable application-facing errors such as BackendUnavailable, ConnectionFailed, NotConnected, UnsupportedCapability, AcquisitionFailed, InvalidConfiguration and DataDecodeFailed.

Map driver exceptions in the adapter, preserve the original exception as cause, and provide safe user-facing messages. Specify repeated connect, disconnect while disconnected, partial connect failure and disconnect failure behavior.

### B3. Simulator
Implement SimulatorBackend against the exact same protocol. It must:
- start disconnected and require explicit connect;
- return clearly labelled simulated identity;
- produce deterministic waveform arrays;
- support deterministic acquisition start/stop/status;
- return deterministic measurements only for implemented functions;
- provide generated screen image or explicit unsupported capability;
- inject reproducible connect/disconnect/acquisition/timeout/malformed/empty waveform/unsupported-feature faults;
- never import or require VISA, network or real driver;
- use seeded data, never flaky randomness.

### B4. Contract tests
Run a reusable contract suite against simulator and mocked Tektronix adapter. Cover success, error mapping, partial-connect cleanup, repeated lifecycle, malformed data and disconnect. Tests must not contact hardware.

**Gate 3:** Simulator passes contract tests; simulator import/use does not import pyvisa or open resources.

## 6. Phase C — application shell and shared UI

Migrate in dependency order:
1. QApplication bootstrap, settings and logging.
2. Main window, menus, toolbar, navigation and status bar.
3. Connection/resource dialog and connection status.
4. Shared widgets, models, delegates and dialogs.
5. Icons, images, Qt resources, styles and translations.
6. Worker/thread infrastructure and cancellation/error propagation.

Rules:
- Preserve signal/slot semantics and thread affinity.
- Long-running I/O must not run on GUI thread.
- Workers must be stoppable and must not outlive owner window/application.
- Never update Qt widgets from worker threads; use signals/queued connections.
- Ensure shutdown cleans workers without indefinite blocking.
- Avoid nested event loops and arbitrary sleeps.
- Namespace DPO4Desk settings; do not silently overwrite old application settings.
- Exclude stale generated files and caches.

Add Qt tests for launch, navigation, dialog validation, simulator connect/disconnect, worker success/error and application shutdown. Run with offscreen Qt in CI.

**Gate 4:** GUI launches disconnected and connects/disconnects to simulator without hardware or GUI freeze.

## 7. Phase D — migrate vertical feature slices

A vertical slice includes UI, service/orchestration, backend method, data model, tests and docs. Do not move widgets disconnected from behavior.

### D1. Connection and identity
Migrate resource selection/validation, connect/disconnect, identity display, timeout/errors, repeated lifecycle and retry.

### D2. Acquisition and waveform
Migrate start/stop/single acquisition only where supported, channel selection/configuration, timebase, waveform read, conversion and plotting. Test empty/invalid data and disconnect. Verify units/scaling from driver docs/tests; never guess.

### D3. Trigger and measurements
Migrate only confirmed driver capabilities. Validate values and unsupported settings. Preserve result units, provenance, validity and error state. Explicitly document simulator/real differences.

### D4. Screenshot and export
Use public driver API. Validate PNG bytes and failure behavior. Export waveform/measurement data with units and metadata. Avoid silent overwrite; test invalid path, permissions and cancellation.

### D5. Automation and logging
Preserve sequence state machine, cancellation and progress. Automation calls application services, not widgets or raw driver APIs. Bound/configure logging and redact secrets. Test disconnect/shutdown during sequence. Add deterministic simulator fault scenarios.

For each slice:
1. Read source implementation and tests.
2. Document current behavior.
3. Port smallest coherent implementation.
4. Add unit and Qt tests.
5. Run targeted tests, full tests and lint.
6. Compare against inventory.
7. Commit with specific message.
8. Update inventory and evidence.

**Gate 5:** Every active feature migrated and tested, or explicitly approved for retirement / recorded blocked. Copying a file is not proof of migration.

## 8. Phase E — remove source coupling and validate install

### E1. Import/dependency audit
Search target code:
~~~bash
grep -RInE 'pyvisa|ResourceManager|\\.query\\(|\\.write\\(|SCPI|dpo4000_utils\\.gui' dpo4desk
~~~

Review each match manually. Adapter imports are expected only in the adapter. Tests may mention forbidden APIs to assert absence. Grep alone is not proof.

### E2. Install scenarios
Test:
1. Clean environment with GUI extras but driver absent: simulator launch works.
2. Clean environment with driver extra: real adapter imports.
3. Built wheel installed in a separate directory: launch works.
4. No repository checkout on PYTHONPATH.
5. Config/log/export directories are safely created using platform conventions.

Build and inspect:
~~~bash
python -m build
python -m pip install --force-reinstall dist/*.whl
python -c "import dpo4desk; print(dpo4desk.__file__)"
~~~

Ensure wheel includes UI assets and excludes tests, caches and developer-only files.

### E3. Platform validation
Run CI on supported Linux and Windows versions. Add macOS only if intended. Document platform limitations; do not silently skip tests.

**Gate 6:** Wheel installs and launches outside checkout; simulator works without driver; real adapter imports with pinned dependency.

## 9. Phase F — regression and HIL readiness

### F1. Regression matrix
Create docs/migration/regression-matrix.md mapping each feature to source behavior, target implementation, unit test, Qt/integration test, simulator scenario, physical HIL requirement, status and evidence.

Minimum scenarios:
- launch without instrument;
- simulator connect/disconnect;
- failed connection/retry;
- normal acquisition;
- empty/malformed waveform;
- disconnect during acquisition;
- stop/cancel and clean shutdown;
- export success and filesystem error;
- preferences save/reload;
- repeated launch;
- simulator-only install without driver.

### F2. Physical HIL plan — preparation only
Write a separate HIL runbook defining supported models/firmware, approved bench/operator/key/reservation, initial/final instrument state, reviewed non-destructive tests, expected results, evidence, stop conditions and recovery. Do not execute it. This runbook does not authorize hardware access.

### F3. Source compatibility
Do not remove old GUI from source repository in this PR. After parity, prepare a separate proposal/PR for deprecation notice, migration instructions, compatibility window and eventual removal. Require explicit maintainer approval.

**Gate 7:** Regression matrix complete; HIL procedure reviewed but not executed; source repo remains safe.

## 10. CI and quality requirements

Required checks:
- Ruff lint and format.
- Unit tests.
- Simulator and mocked adapter contract tests.
- Qt smoke/integration tests offscreen.
- Package build and wheel-content check.
- Import/dependency-boundary test.
- pip check.
- Supported OS/Python matrix.

Add timeouts to CI and potentially hanging tests. Preserve logs/reports as artifacts. Skipped tests need reasons and tracked follow-up. Coverage is diagnostic; establish a realistic threshold after measuring rather than inventing one.

## 11. Failure handling and rollback

Stop and report if behavior is unknown, driver API/return shape ambiguous, driver behavior change required, tests fail for unknown reason, user changes may be overwritten, branch advanced unsafely, test unexpectedly accesses hardware/network, or repository protection would need bypassing.

Rollback:
- Prefer corrective commit over history rewrite.
- Revert only isolated faulty migration commit.
- Never delete source implementation during extraction.
- Never force-push or amend shared commits.
- Preserve failing logs/artifacts.
- If a vertical slice breaks GUI, revert that slice and report regression.

## 12. PR and merge policy

PR #1 remains draft during implementation. Update description with completed scope, source commit SHAs, inventory/regression links, exact test commands/results, limitations/blockers and honest HIL status.

Do not merge until explicitly requested and all gates pass. Before review verify clean tree, current base, all required checks green, no unresolved P0/P1, no unexplained active-feature omissions, wheel and simulator work, driver remains independent and HIL claims are accurate.

## 13. Required phase execution report

Append to docs/migration/execution-log.md or provide in PR:

~~~text
Run ID:
Date/time UTC:
Agent/model:
Source repository commit:
Target branch and HEAD:
Phase:
Status: PASS / FAIL / BLOCKED / PARTIAL

Changes:
- path — summary

Commands:
- command:
  exit code:
  key output:

Tests:
- test:
  result:
  evidence:

Feature inventory:
- feature:
  previous -> new status:
  evidence:

Failures/blockers:
- symptom:
  reproduction:
  suspected cause (label as hypothesis):
  next action:

Safety:
- Physical hardware accessed: NO
- VISA/network instrument session opened: NO
- Source repository modified: NO

Next phase recommendation:
~~~

A phase is not PASS if any required command was not run or any acceptance criterion remains unmet.

## 14. Definition of done

- [ ] Feature inventory accounts for every GUI-related source file.
- [ ] Active features migrated/tested or explicitly approved for retirement.
- [ ] DPO4Desk independently installable from wheel.
- [ ] GUI starts disconnected.
- [ ] Simulator is deterministic, offline and contract-compliant.
- [ ] Mocked Tektronix adapter passes applicable contract tests.
- [ ] Driver dependency pinned/reproducible and isolated behind adapter.
- [ ] No GUI widget/service performs raw SCPI or VISA operations.
- [ ] Worker lifecycle, cancellation and shutdown tested.
- [ ] Regression matrix complete.
- [ ] CI green across supported matrix.
- [ ] No unresolved P0/P1 defects.
- [ ] Driver repository not damaged or prematurely stripped of GUI.
- [ ] Physical HIL status reported separately and honestly.
- [ ] Maintainer explicitly reviewed and authorized merge.

**Final instruction to the coding agent:** optimize for correctness, traceability and preservation of behavior—not number of files moved or speed. When uncertain, inspect and document. When blocked, stop at the gate. Never manufacture evidence.
