# Changelog

## 0.1.0 - Unreleased

First standalone release, extracted from `Tektronix_DPO4000_utils`.

### Added
- Composed PySide6 shell with Connection, Acquisition, Channels, Measurement, Trigger,
  Display, File, Trend, Export, Recipe, Evidence, Automation, Logger, Live View and Log pages.
- `ScopeBackend` contract with a deterministic simulator and a real adapter
  (`TektronixDriverBackend`) as the only module that imports the driver.
- GUI-owned workflow layer (trend, rules, recipe, evidence, scientific export, automation,
  logger, live stream).
- GPL-3.0-only license.

### Known limitations
- **Not hardware-qualified.** No physical HIL evidence exists; simulator, mocked-driver and
  hosted CI results are not hardware evidence.
- Only the EDGE trigger can be configured; triggered-image and automation/logger
  profile, retention and reporting panels are not rebuilt in the UI.
- The evidence bundle is hash-verified (SHA-256), not cryptographically signed.
- The driver is pinned by commit through the `driver` extra and is not on PyPI.
- No executable or Flatpak packaging.
