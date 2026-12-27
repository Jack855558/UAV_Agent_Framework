
import asyncio

from unittest.mock import AsyncMock, MagicMock

import pytest

from simulation.flight.controller import FlightController
from verification.flight_verifier import FlightVerifier


@pytest.fixture
def connection():

    connection = MagicMock()

    connection.get_flight_state = AsyncMock(
        return_value={
            "armed": True,
            "in_air": True
        }
    )

    connection.get_local_position = AsyncMock(
        return_value={
            "position": {
                "north_m": 1.0,
                "east_m": 2.0,
                "down_m": -5.0
            }
        }
    )

    offboard = connection.system.offboard

    offboard.start = AsyncMock()
    offboard.stop = AsyncMock()

    offboard.set_position_ned = AsyncMock()

    offboard.is_active = AsyncMock(
        return_value=True
    )

    return connection


def test_start_position_control(connection):

    controller = FlightController(connection)

    result = asyncio.run(
        controller.start_position_control()
    )

    assert result["success"]

    offboard = connection.system.offboard

    offboard.set_position_ned.assert_awaited_once()
    offboard.start.assert_awaited_once()

    setpoint = (
        offboard.set_position_ned.call_args.args[0]
    )

    assert setpoint.north_m == 1.0
    assert setpoint.east_m == 2.0
    assert setpoint.down_m == -5.0

    assert offboard.mock_calls[0][0] == (
        "set_position_ned"
    )

    assert offboard.mock_calls[1][0] == "start"


@pytest.mark.parametrize(
    "armed, airborne",
    [
        (False, False),
        (True, False),
        (False, True)
    ]
)
def test_position_control_requires_flight(
    connection,
    armed,
    airborne
):

    connection.get_flight_state.return_value = {
        "armed": armed,
        "in_air": airborne
    }

    controller = FlightController(connection)

    with pytest.raises(
        RuntimeError,
        match="airborne UAV"
    ):

        asyncio.run(
            controller.start_position_control()
        )

    connection.system.offboard.start.assert_not_awaited()


def test_set_position_target(connection):

    controller = FlightController(connection)

    result = asyncio.run(
        controller.set_position_target(
            5.0,
            0.0,
            -5.0
        )
    )

    assert result["success"]

    setpoint = (
        connection.system.offboard
        .set_position_ned.call_args.args[0]
    )

    assert setpoint.north_m == 5.0
    assert setpoint.east_m == 0.0
    assert setpoint.down_m == -5.0


def test_target_requires_offboard_mode(connection):

    connection.system.offboard.is_active.return_value = (
        False
    )

    controller = FlightController(connection)

    with pytest.raises(
        RuntimeError,
        match="not active"
    ):

        asyncio.run(
            controller.set_position_target(
                5.0,
                0.0,
                -5.0
            )
        )

    connection.system.offboard.set_position_ned.assert_not_awaited()


@pytest.mark.parametrize(
    "value",
    [
        True,
        None,
        "5",
        float("nan"),
        float("inf"),
        float("-inf")
    ]
)
def test_invalid_position_target(
    connection,
    value
):

    controller = FlightController(connection)

    with pytest.raises(ValueError):

        asyncio.run(
            controller.set_position_target(
                value,
                0,
                -5
            )
        )

    connection.system.offboard.set_position_ned.assert_not_awaited()


def test_stop_position_control(connection):

    controller = FlightController(connection)

    result = asyncio.run(
        controller.stop_position_control()
    )

    assert result["success"]

    connection.system.offboard.stop.assert_awaited_once()


def test_stop_inactive_position_control(connection):

    connection.system.offboard.is_active.return_value = (
        False
    )

    controller = FlightController(connection)

    result = asyncio.run(
        controller.stop_position_control()
    )

    assert result["success"]

    connection.system.offboard.stop.assert_not_awaited()


def test_offboard_start_failure(connection):

    connection.system.offboard.start.side_effect = (
        RuntimeError("Offboard start failed")
    )

    controller = FlightController(connection)

    with pytest.raises(
        RuntimeError,
        match="Offboard start failed"
    ):

        asyncio.run(
            controller.start_position_control()
        )


def test_target_position_from_origin():

    result = FlightVerifier.calculate_target_position(
        {
            "north_m": 0,
            "east_m": 0,
            "down_m": 0
        },
        north_offset_m=5,
        altitude_offset_m=5
    )

    assert result == {
        "north_m": 5,
        "east_m": 0,
        "down_m": -5
    }


def test_target_position_from_nonzero_origin():

    result = FlightVerifier.calculate_target_position(
        {
            "north_m": 2,
            "east_m": 3,
            "down_m": -1
        },
        north_offset_m=5,
        east_offset_m=-2,
        altitude_offset_m=4
    )

    assert result == {
        "north_m": 7,
        "east_m": 1,
        "down_m": -5
    }


def test_negative_altitude_offset():

    result = FlightVerifier.calculate_target_position(
        {
            "north_m": 0,
            "east_m": 0,
            "down_m": -5
        },
        altitude_offset_m=-2
    )

    assert result["down_m"] == -3


def test_zero_position_offset():

    initial = {
        "north_m": 1,
        "east_m": 2,
        "down_m": -5
    }

    result = FlightVerifier.calculate_target_position(
        initial
    )

    assert result == initial
    assert result is not initial


@pytest.mark.parametrize(
    "value",
    [
        True,
        None,
        "5",
        float("nan"),
        float("inf"),
        float("-inf")
    ]
)
def test_invalid_position_offset(value):

    with pytest.raises(ValueError):

        FlightVerifier.calculate_target_position(
            {
                "north_m": 0,
                "east_m": 0,
                "down_m": 0
            },
            north_offset_m=value
        )
