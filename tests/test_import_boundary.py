"""Executable guards for the GUI/driver import boundary."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "dpo4desk"
DRIVER_ADAPTER = PACKAGE / "backend" / "driver.py"
FORBIDDEN_ROOTS = {"dpo4000_utils", "pyvisa", "visa", "tektronix_utils"}


def _import_root(node: ast.AST) -> str | None:
    if isinstance(node, ast.Import):
        return node.names[0].name.partition(".")[0]
    if isinstance(node, ast.ImportFrom) and node.level == 0:
        return (node.module or "").partition(".")[0]
    return None


def _driver_imports() -> list[tuple[Path, int, str]]:
    violations: list[tuple[Path, int, str]] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        if path == DRIVER_ADAPTER:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            root = _import_root(node)
            if root in FORBIDDEN_ROOTS:
                violations.append((path, node.lineno, root))
    return violations


def test_only_driver_adapter_imports_driver_or_visa() -> None:
    violations = _driver_imports()
    assert violations == [], "\n".join(
        f"{path.relative_to(ROOT)}:{line}: forbidden import root {root!r}"
        for path, line, root in violations
    )


def test_driver_adapter_imports_are_lazy() -> None:
    tree = ast.parse(DRIVER_ADAPTER.read_text(encoding="utf-8"), filename=str(DRIVER_ADAPTER))
    found: list[tuple[int, bool]] = []

    def walk(node: ast.AST, inside_function: bool = False) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            inside_function = True
        if _import_root(node) == "dpo4000_utils":
            found.append((getattr(node, "lineno", 0), inside_function))
        for child in ast.iter_child_nodes(node):
            walk(child, inside_function)

    walk(tree)
    assert found, "The adapter must explicitly import the supported driver API."
    assert all(inside for _, inside in found), (
        "Driver imports in dpo4desk/backend/driver.py must remain lazy so the GUI "
        "can start without the driver extra."
    )


def test_lazy_adapter_import_does_not_open_visa() -> None:
    source = DRIVER_ADAPTER.read_text(encoding="utf-8")
    assert "pyvisa" not in source
    assert "ResourceManager" not in source
    assert ".query(" not in source
    assert ".write(" not in source
    assert 'getattr(scope, "scope"' not in source
    assert "getattr(scope, 'scope'" not in source
