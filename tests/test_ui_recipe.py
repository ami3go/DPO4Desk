from __future__ import annotations

import json

from PySide6.QtCore import Qt

from dpo4desk.backend import SimulatorBackend
from dpo4desk.ui import MainWindow
from dpo4desk.workflows.recipe import RecipeRunState


def test_recipe_page_loads_runs_and_saves_recipe(tmp_path, qtbot) -> None:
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

    recipe_path = tmp_path / "recipe.json"
    recipe_path.write_text(
        json.dumps(
            {
                "version": 1,
                "name": "ui recipe",
                "steps": [
                    {
                        "kind": "call",
                        "name": "Acquire setup",
                        "method": "configure_acquisition",
                        "args": [
                            {
                                "mode": "AVERAGE",
                                "average_count": 32,
                                "record_length": 10000,
                            }
                        ],
                    },
                    {
                        "kind": "call",
                        "name": "Identity",
                        "method": "query_identity",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    qtbot.waitUntil(lambda: connection.resource.count() > 0, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)
    assert window.navigation.item(9).text() == "Recipe"
    window.navigation.setCurrentRow(9)

    qtbot.mouseClick(connection.connect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: backend.connected, timeout=3000)
    qtbot.waitUntil(lambda: not connection._busy, timeout=3000)

    recipe_page.recipe_path.setText(str(recipe_path))
    qtbot.mouseClick(recipe_page.load_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: recipe_page.recipe is not None, timeout=3000)
    assert recipe_page.steps_table.rowCount() == 2
    assert recipe_page.run_button.isEnabled()

    qtbot.mouseClick(recipe_page.run_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: recipe_page.last_result is not None, timeout=5000)
    qtbot.waitUntil(lambda: not recipe_page.running, timeout=3000)
    result = recipe_page.last_result
    assert result is not None
    assert result.state is RecipeRunState.COMPLETED
    assert backend.get_acquisition_setup().mode == "AVERAGE"
    assert recipe_page.steps_table.item(0, 3).text() == "Done"
    assert recipe_page.steps_table.item(1, 3).text() == "Done"

    saved_path = tmp_path / "saved.json"
    recipe_page.recipe_path.setText(str(saved_path))
    qtbot.mouseClick(recipe_page.save_button, Qt.MouseButton.LeftButton)
    assert saved_path.exists()
    payload = json.loads(saved_path.read_text(encoding="utf-8"))
    assert payload["name"] == "ui recipe"

    qtbot.mouseClick(connection.disconnect_button, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not backend.connected, timeout=3000)
    assert not recipe_page.run_button.isEnabled()
