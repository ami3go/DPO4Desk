from __future__ import annotations

import json

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow
from dpo4desk.workflows.evidence import verify_evidence_bundle


def test_evidence_page_bundles_latest_recipe_result(tmp_path, qtbot) -> None:
    backend = SimulatorBackend()
    window = MainWindow(
        backend,
        backend_name="simulator",
        preferences_path=tmp_path / "preferences.json",
        persist_preferences=False,
    )
    qtbot.addWidget(window)
    window.show()
    connection = window.connection_page
    recipe_page = window.recipe_page
    evidence = window.evidence_page

    recipe_path = tmp_path / "recipe.json"
    recipe_path.write_text(
        json.dumps(
            {
                "version": 1,
                "name": "evidence source",
                "steps": [
                    {
                        "kind": "call",
                        "name": "Identity",
                        "method": "query_identity",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    window.navigation.setCurrentRow(9)
    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)

    recipe_page.recipe_path.setText(str(recipe_path))
    qtbot.mouseClick(recipe_page.load_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: recipe_page.recipe is not None, timeout=3000)
    qtbot.mouseClick(recipe_page.run_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: recipe_page.last_result is not None, timeout=5000)
    qtbot.waitUntil(lambda: not recipe_page.running, timeout=3000)
    qtbot.waitUntil(lambda: evidence.recipe_result is not None, timeout=3000)

    assert window.navigation.item(10).text() == "Evidence"
    window.navigation.setCurrentRow(10)
    qtbot.waitUntil(lambda: evidence.save_button.isEnabled(), timeout=3000)

    bundle_path = tmp_path / "evidence.dpoe"
    evidence.path.setText(str(bundle_path))
    qtbot.mouseClick(evidence.save_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: evidence.last_result is not None, timeout=5000)
    qtbot.waitUntil(lambda: not evidence.busy, timeout=3000)
    result = evidence.last_result
    assert result is not None
    assert result.path == bundle_path
    assert bundle_path.exists()
    verification = verify_evidence_bundle(bundle_path)
    assert verification.artifact_count >= 3

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not evidence.busy, timeout=3000)
    assert not evidence.save_button.isEnabled()
