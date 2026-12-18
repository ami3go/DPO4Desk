from __future__ import annotations

from dpo4desk.backend import (
    AcquisitionConfiguration,
    MeasurementConfiguration,
    SimulatorBackend,
)
from dpo4desk.workflows.recipe import (
    Recipe,
    RecipeRunState,
    RecipeSequencer,
    RecipeStep,
)
from dpo4desk.workflows.recipe_target import BackendRecipeTarget


def test_backend_recipe_target_runs_supported_steps(tmp_path) -> None:
    backend = SimulatorBackend()
    backend.connect("SIM::RESOURCE::INSTR")
    target = BackendRecipeTarget(backend)
    recipe = Recipe(
        "target",
        (
            RecipeStep.call(
                "configure_acquisition",
                AcquisitionConfiguration(
                    mode="AVERAGE",
                    average_count=32,
                    record_length=10_000,
                ),
            ),
            RecipeStep.call(
                "configure_measurement",
                MeasurementConfiguration(
                    slot=1,
                    measurement_type="MAXIMUM",
                    source1="CH1",
                ),
            ),
            RecipeStep.call("read_measurement_value", 1),
            RecipeStep.call("save_image_path", tmp_path / "recipe.png"),
        ),
    )

    result = RecipeSequencer(target).run(recipe)

    assert result.state is RecipeRunState.COMPLETED
    assert backend.get_acquisition_setup().mode == "AVERAGE"
    assert result.steps[2].value == "1.100"
    assert (tmp_path / "recipe.png").exists()
