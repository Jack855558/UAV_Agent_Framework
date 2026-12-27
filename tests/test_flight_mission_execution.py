
import asyncio

from unittest.mock import (
    AsyncMock,
    MagicMock,
    patch
)

import pytest

from experiments.run_single_uav_mission import (
    execute_flight_mission,
    CONFIGURATION
)


MODULE = "experiments.run_single_uav_mission"


@pytest.fixture
def mission_context():

    connection = MagicMock()

    connection.get_flight_state = AsyncMock(
        return_value={
            "armed": True,
            "in_air": True
        }
    )

    gazebo = MagicMock()

    configuration = {
        **CONFIGURATION,
        "hover_duration_seconds": 0.03
    }

    baseline = {
        "px4_position": {
            "north_m": 0,
            "east_m": 0,
            "down_m": 0
        },
        "gazebo_position": {
            "x": 0,
            "y": 0,
            "z": 0
        }
    }

    results = {
        "stages": {}
    }

    observation = {
        "px4_position": {
            "north_m": 0,
            "east_m": 0,
            "down_m": -5
        },
        "gazebo_position": {
            "x": 0,
            "y": 0,
            "z": 5
        },
        "flight_state": {
            "armed": True,
            "in_air": True
        }
    }

    return (
        connection,
        gazebo,
        configuration,
        baseline,
        results,
        observation
    )


def build_controller():

    controller = MagicMock()

    for name in (
        "configure_takeoff",
        "arm",
        "takeoff",
        "land"
    ):

        setattr(
            controller,
            name,
            AsyncMock(
                return_value={"success": True}
            )
        )

    return controller


def test_successful_mission(mission_context):

    (
        connection,
        gazebo,
        configuration,
        baseline,
        results,
        observation
    ) = mission_context

    controller = build_controller()

    original_sleep = asyncio.sleep

    async def short_sleep(seconds):

        await original_sleep(0.001)

    with (
        patch(
            f"{MODULE}.FlightController",
            return_value=controller
        ),
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            return_value={"success": True}
        ),
        patch(
            f"{MODULE}.collect_observation",
            new_callable=AsyncMock,
            return_value=observation
        ),
        patch(
            f"{MODULE}.asyncio.sleep",
            side_effect=short_sleep
        ), 
        patch(
            f"{MODULE}.execute_horizontal_movement",
            new_callable=AsyncMock,
            return_value={"success": True}
        ),
    ):

        result = asyncio.run(
            execute_flight_mission(
                connection,
                gazebo,
                configuration,
                baseline,
                results
            )
        )

    assert result["success"]

    controller.configure_takeoff.assert_awaited_once_with(
        5.0
    )

    controller.arm.assert_awaited_once()

    controller.takeoff.assert_awaited_once()

    controller.land.assert_awaited_once()

    assert results["stages"][
        "hover_verification"
    ]["success"]

    assert "recovery_landing" not in results["stages"]


def test_configuration_failure(mission_context):

    connection, gazebo, config, baseline, results, _ = (
        mission_context
    )

    controller = build_controller()

    controller.configure_takeoff.return_value = {
        "success": False
    }

    with patch(
        f"{MODULE}.FlightController",
        return_value=controller
    ):

        with pytest.raises(
            RuntimeError,
            match="Takeoff configuration failed"
        ):

            asyncio.run(
                execute_flight_mission(
                    connection,
                    gazebo,
                    config,
                    baseline,
                    results
                )
            )

    controller.arm.assert_not_awaited()

    controller.takeoff.assert_not_awaited()

    assert "recovery_landing" not in results["stages"]


@pytest.mark.parametrize(
    "failed_stage",
    [
        "arm",
        "takeoff"
    ]
)
def test_command_failure_triggers_recovery(
    mission_context,
    failed_stage
):

    connection, gazebo, config, baseline, results, _ = (
        mission_context
    )

    controller = build_controller()

    getattr(
        controller,
        failed_stage
    ).return_value = {"success": False}

    with (
        patch(
            f"{MODULE}.FlightController",
            return_value=controller
        ),
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            return_value={"success": True}
        )
    ):

        with pytest.raises(RuntimeError):

            asyncio.run(
                execute_flight_mission(
                    connection,
                    gazebo,
                    config,
                    baseline,
                    results
                )
            )

    controller.land.assert_awaited_once()

    assert results["stages"][
        "recovery_landing"
    ]["success"]


def test_failed_takeoff_verification(
    mission_context
):

    connection, gazebo, config, baseline, results, _ = (
        mission_context
    )

    controller = build_controller()

    with (
        patch(
            f"{MODULE}.FlightController",
            return_value=controller
        ),
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            side_effect=[
                {"success": True},
                {"success": False},
                {"success": True}
            ]
        )
    ):

        with pytest.raises(
            RuntimeError,
            match="Takeoff verification failed"
        ):

            asyncio.run(
                execute_flight_mission(
                    connection,
                    gazebo,
                    config,
                    baseline,
                    results
                )
            )

    assert results["stages"][
        "recovery_landing"
    ]["success"]

    assert "hover_verification" not in results["stages"]


def test_recovery_failure_preserves_error(
    mission_context
):

    connection, gazebo, config, baseline, results, _ = (
        mission_context
    )

    controller = build_controller()

    controller.arm.side_effect = RuntimeError(
        "Original arm failure"
    )

    controller.land.side_effect = RuntimeError(
        "Recovery failure"
    )

    with patch(
        f"{MODULE}.FlightController",
        return_value=controller
    ):

        with pytest.raises(
            RuntimeError,
            match="Original arm failure"
        ):

            asyncio.run(
                execute_flight_mission(
                    connection,
                    gazebo,
                    config,
                    baseline,
                    results
                )
            )

    recovery = results["stages"][
        "recovery_landing"
    ]

    assert not recovery["success"]

    assert "Recovery failure" in recovery["error"]


def test_failed_recovery_verification(
    mission_context
):

    connection, gazebo, config, baseline, results, _ = (
        mission_context
    )

    controller = build_controller()

    controller.arm.return_value = {
        "success": False
    }

    with (
        patch(
            f"{MODULE}.FlightController",
            return_value=controller
        ),
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            return_value={"success": False}
        )
    ):

        with pytest.raises(RuntimeError):

            asyncio.run(
                execute_flight_mission(
                    connection,
                    gazebo,
                    config,
                    baseline,
                    results
                )
            )

    assert not results["stages"][
        "recovery_landing"
    ]["success"]
