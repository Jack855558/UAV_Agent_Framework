
import asyncio

from unittest.mock import MagicMock, AsyncMock

import pytest

from simulation.flight.controller import FlightController


def make_controller():

    connection = MagicMock()

    connection.get_health = AsyncMock(
        return_value={
            "local_position_ok": True,
            "global_position_ok": True,
            "home_position_ok": True,
            "armable": True
        }
    )

    connection.get_flight_state = AsyncMock(
        return_value={
            "armed": False,
            "in_air": False,
            "flight_mode": "HOLD"
        }
    )

    action = connection.system.action

    action.set_takeoff_altitude = AsyncMock()
    action.arm = AsyncMock()
    action.takeoff = AsyncMock()
    action.land = AsyncMock()

    controller = FlightController(connection)

    return controller, connection


def test_controller_initialization():

    controller, connection = make_controller()

    assert controller.connection is connection
    assert controller.command_timeout == 15.0


@pytest.mark.parametrize(
    "timeout",
    [0, -1, True, None, "15", float("nan"), float("inf")]
)
def test_invalid_command_timeout(timeout):

    with pytest.raises(ValueError):

        FlightController(
            MagicMock(),
            command_timeout=timeout
        )


@pytest.mark.parametrize(
    "altitude",
    [2.0, 5.0, 10.0]
)
def test_valid_takeoff_altitude(altitude):

    controller, connection = make_controller()

    result = asyncio.run(
        controller.configure_takeoff(altitude)
    )

    assert result["success"]
    assert result["altitude_m"] == altitude

    connection.system.action.set_takeoff_altitude\
        .assert_awaited_once_with(altitude)


@pytest.mark.parametrize(
    "altitude",
    [
        -1, 0, 1, 11, True,
        None, "5", float("nan"), float("inf")
    ]
)
def test_invalid_takeoff_altitude(altitude):

    controller, connection = make_controller()

    with pytest.raises(ValueError):

        asyncio.run(
            controller.configure_takeoff(altitude)
        )

    connection.system.action.set_takeoff_altitude\
        .assert_not_awaited()


def test_arm_success():

    controller, connection = make_controller()

    result = asyncio.run(controller.arm())

    assert result["success"]

    connection.system.action.arm\
        .assert_awaited_once()


def test_arm_rejects_unhealthy_uav():

    controller, connection = make_controller()

    connection.get_health.return_value["armable"] = False

    with pytest.raises(RuntimeError):

        asyncio.run(controller.arm())

    connection.system.action.arm\
        .assert_not_awaited()


def test_arm_rejects_already_armed_uav():

    controller, connection = make_controller()

    connection.get_flight_state.return_value["armed"] = True

    with pytest.raises(RuntimeError):

        asyncio.run(controller.arm())

    connection.system.action.arm\
        .assert_not_awaited()


def test_arm_rejects_airborne_uav():

    controller, connection = make_controller()

    connection.get_flight_state.return_value["in_air"] = True

    with pytest.raises(RuntimeError):

        asyncio.run(controller.arm())

    connection.system.action.arm\
        .assert_not_awaited()


def test_takeoff_success():

    controller, connection = make_controller()

    connection.get_flight_state.return_value["armed"] = True

    result = asyncio.run(controller.takeoff())

    assert result["success"]

    connection.system.action.takeoff\
        .assert_awaited_once()


def test_takeoff_rejects_disarmed_uav():

    controller, connection = make_controller()

    with pytest.raises(RuntimeError):

        asyncio.run(controller.takeoff())

    connection.system.action.takeoff\
        .assert_not_awaited()


def test_takeoff_rejects_airborne_uav():

    controller, connection = make_controller()

    connection.get_flight_state.return_value.update({
        "armed": True,
        "in_air": True
    })

    with pytest.raises(RuntimeError):

        asyncio.run(controller.takeoff())

    connection.system.action.takeoff\
        .assert_not_awaited()


def test_land_success():

    controller, connection = make_controller()

    result = asyncio.run(controller.land())

    assert result["success"]

    connection.system.action.land\
        .assert_awaited_once()


def test_command_requires_connection():

    controller, connection = make_controller()

    connection.require_connection.side_effect = (
        RuntimeError("Not connected.")
    )

    with pytest.raises(RuntimeError):

        asyncio.run(controller.land())

    connection.system.action.land\
        .assert_not_awaited()


def test_command_failure_propagates():

    controller, connection = make_controller()

    connection.system.action.land.side_effect = (
        RuntimeError("Controlled command failure.")
    )

    with pytest.raises(
        RuntimeError,
        match="Controlled command failure"
    ):

        asyncio.run(controller.land())


def test_command_timeout():

    controller, connection = make_controller()

    controller.command_timeout = 0.01

    async def delayed_command():

        await asyncio.sleep(1)

    connection.system.action.land.side_effect = (
        delayed_command
    )

    with pytest.raises(TimeoutError):

        asyncio.run(controller.land())
