
import asyncio

from unittest.mock import (
    AsyncMock,
    MagicMock,
    patch
)

import pytest

from verification.flight_verifier import FlightVerifier

from experiments.run_single_uav_mission import (
    CONFIGURATION,
    execute_horizontal_movement
)


MODULE = "experiments.run_single_uav_mission"


def baseline():

    return {
        "px4_position": {
            "north_m": 1,
            "east_m": 2,
            "down_m": 0.2
        },
        "gazebo_position": {
            "x": 10,
            "y": 20,
            "z": 0.1
        }
    }


def observation(
    north=5,
    east=0,
    altitude=5,
    gazebo_north=None
):

    if gazebo_north is None:

        gazebo_north = north

    return {
        "px4_position": {
            "north_m": 1 + north,
            "east_m": 2 + east,
            "down_m": 0.2 - altitude
        },
        "gazebo_position": {
            "x": 10 + east,
            "y": 20 + gazebo_north,
            "z": 0.1 + altitude
        },
        "flight_state": {
            "armed": True,
            "in_air": True
        }
    }


@pytest.mark.parametrize(
    "north,east,altitude",
    [
        (5, 0, 5),
        (0, 5, 5),
        (-5, 0, 5),
        (0, -5, 5),
        (3, 4, 5),
        (0, 0, 0),
        (0, 0, -2)
    ]
)
def test_coordinate_conversion(
    north,
    east,
    altitude
):

    result = (
        FlightVerifier.calculate_relative_displacements(
            baseline(),
            observation(north, east, altitude)
        )
    )

    expected = {
        "north_m": north,
        "east_m": east,
        "down_m": -altitude
    }

    assert result["px4"] == pytest.approx(expected)

    assert result["gazebo"] == pytest.approx(expected)

    assert result["discrepancy_m"] == pytest.approx(0)


def test_verified_destination():

    result = FlightVerifier().verify_displacement(
        baseline(),
        observation(),
        {
            "north_m": 5,
            "east_m": 0,
            "down_m": -5
        }
    )

    assert result["success"]
    assert result["failed_checks"] == []


def test_incorrect_gazebo_destination():

    result = FlightVerifier().verify_displacement(
        baseline(),
        observation(gazebo_north=3),
        {
            "north_m": 5,
            "east_m": 0,
            "down_m": -5
        }
    )

    assert not result["success"]

    assert result["checks"]["px4_position"]

    assert not result["checks"]["gazebo_position"]

    assert not result["checks"][
        "measurement_agreement"
    ]


def test_matching_incorrect_destination():

    result = FlightVerifier().verify_displacement(
        baseline(),
        observation(north=3),
        {
            "north_m": 5,
            "east_m": 0,
            "down_m": -5
        }
    )

    assert not result["success"]

    assert result["checks"]["measurement_agreement"]


def test_invalid_gazebo_measurement():

    sample = observation()

    sample["gazebo_position"]["x"] = float("nan")

    with pytest.raises(ValueError):

        FlightVerifier.calculate_relative_displacements(
            baseline(),
            sample
        )


@pytest.fixture
def movement_context():

    controller = MagicMock()

    for name in (
        "start_position_control",
        "set_position_target",
        "stop_position_control"
    ):

        setattr(
            controller,
            name,
            AsyncMock(
                return_value={"success": True}
            )
        )

    connection = MagicMock()

    gazebo = MagicMock()

    configuration = {
        **CONFIGURATION,
        "destination_hover_seconds": 0.01
    }

    results = {"stages": {}}

    return (
        controller,
        connection,
        gazebo,
        configuration,
        results
    )


def run_movement(context):

    controller, connection, gazebo, config, results = (
        context
    )

    return asyncio.run(
        execute_horizontal_movement(
            controller,
            connection,
            gazebo,
            config,
            baseline(),
            results
        )
    )


def test_successful_movement(movement_context):

    controller, _, _, _, results = movement_context

    with (
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            return_value={"success": True}
        ),
        patch(
            f"{MODULE}.collect_observation",
            new_callable=AsyncMock,
            side_effect=lambda *args: observation()
        )
    ):

        result = run_movement(movement_context)

    assert result["success"]

    controller.set_position_target.assert_awaited_once_with(
        north_m=6,
        east_m=2,
        down_m=-4.8
    )

    controller.stop_position_control.assert_awaited_once()

    assert results["stages"]["destination_hold"]["success"]


def test_destination_failure(movement_context):

    controller, _, _, _, results = movement_context

    with patch(
        f"{MODULE}.wait_for_verification",
        new_callable=AsyncMock,
        return_value={"success": False}
    ):

        with pytest.raises(
            RuntimeError,
            match="Destination verification failed"
        ):

            run_movement(movement_context)

    controller.stop_position_control.assert_awaited_once()

    assert "destination_hold" not in results["stages"]


def test_offboard_start_failure(movement_context):

    controller, _, _, _, _ = movement_context

    controller.start_position_control.side_effect = (
        RuntimeError("Startup failure")
    )

    with pytest.raises(
        RuntimeError,
        match="Startup failure"
    ):

        run_movement(movement_context)

    controller.stop_position_control.assert_awaited_once()

    controller.set_position_target.assert_not_awaited()


def test_movement_command_failure(movement_context):

    controller, _, _, _, _ = movement_context

    controller.set_position_target.return_value = {
        "success": False
    }

    with pytest.raises(
        RuntimeError,
        match="Movement command failed"
    ):

        run_movement(movement_context)

    controller.stop_position_control.assert_awaited_once()


def test_destination_hold_failure(movement_context):

    controller, _, _, _, results = movement_context

    with (
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            return_value={"success": True}
        ),
        patch(
            f"{MODULE}.collect_observation",
            new_callable=AsyncMock,
            side_effect=lambda *args: observation(north=3)
        )
    ):

        with pytest.raises(
            RuntimeError,
            match="Destination hold failed"
        ):

            run_movement(movement_context)

    controller.stop_position_control.assert_awaited_once()

    assert not results["stages"]["destination_hold"]["success"]


def test_offboard_shutdown_failure(movement_context):

    controller, _, _, _, results = movement_context

    controller.stop_position_control.side_effect = (
        RuntimeError("Shutdown failure")
    )

    with (
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            return_value={"success": True}
        ),
        patch(
            f"{MODULE}.collect_observation",
            new_callable=AsyncMock,
            side_effect=lambda *args: observation()
        )
    ):

        with pytest.raises(
            RuntimeError,
            match="Position control shutdown failed"
        ):

            run_movement(movement_context)

    assert not results["stages"][
        "position_control_stop"
    ]["success"]


@pytest.mark.parametrize(
    "north,east",
    [
        (0, 0),
        (11, 0),
        (8, 8),
        (float("nan"), 0),
        (True, 0)
    ]
)
def test_invalid_movement_distance(
    movement_context,
    north,
    east
):

    controller, _, _, config, _ = movement_context

    config["north_offset_m"] = north

    config["east_offset_m"] = east

    with pytest.raises(ValueError):

        run_movement(movement_context)

    controller.start_position_control.assert_not_awaited()
