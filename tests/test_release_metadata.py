from __future__ import annotations

from pathlib import Path

import dpo4desk

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_package_version_matches_pyproject() -> None:
    assert dpo4desk.__version__ == PYPROJECT["project"]["version"]


def test_license_is_declared_and_shipped() -> None:
    project = PYPROJECT["project"]
    assert project["license"] == "GPL-3.0-only"
    assert project["license-files"] == ["LICENSE"]
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "GNU GENERAL PUBLIC LICENSE" in text and "Version 3, 29 June 2007" in text


def test_driver_extra_is_pinned_to_an_exact_commit() -> None:
    (requirement,) = PYPROJECT["project"]["optional-dependencies"]["driver"]
    assert requirement.startswith("dpo4000-utils @ git+https://github.com/")
    assert len(requirement.rsplit("@", 1)[1]) == 40


def test_readme_does_not_overclaim_signing_or_stale_branch() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "signed evidence bundle" not in readme
    assert "feature/extract-gui-from-driver" not in readme
    assert "no cryptographic signature" in readme


def test_changelog_states_not_hardware_qualified() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Not hardware-qualified" in changelog


def test_readme_screenshots_exist_and_are_labelled_simulated() -> None:
    import re

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", readme)
    assert images, "README should include screenshots"
    for relative in images:
        assert (ROOT / relative).is_file(), relative
    assert "simulator backend" in readme and "not a physical instrument" in readme
