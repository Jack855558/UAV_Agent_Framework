
import asyncio

from types import SimpleNamespace
from unittest.mock import MagicMock, AsyncMock

import pytest

from simulation.px4.connection import PX4Connection


async def stream(*values):

    for value in values:

        yield value


def make_system():

    system = MagicMock()

    system.connect = AsyncMock()

    system.core.connection_state.side_effect = (
        lambda: stream(
            SimpleNamespace(is_connected=False),
            SimpleNamespace(is_connected=True)
        )
    )

    system.telemetry.health.side_effect = (
        lambda: stream(
            SimpleNamespace(
                is_local_position_ok=True,
                is_global_position_ok=True,
                is_home_position_ok=True,
                is_armable=True
            )
        )
    )

    system.telemetry.position.side_effect = (
        lambda: stream(
            SimpleNamespace(
                latitude_deg=47.0,
                longitude_deg=8.0,
                absolute_altitude_m=500.0,
                relative_altitude_m=0.0
            )
        )
    )

    system.telemetry.position_velocity_ned.side_effect = (
        lambda: stream(
            SimpleNamespace(
                position=SimpleNamespace(
                    north_m=1.0,
                    east_m=2.0,
                    down_m=-3.0
                ),
                velocity=SimpleNamespace(
                    north_m_s=0.1,
                    east_m_s=0.2,
                    down_m_s=0.0
                )
            )
        )
    )

    system.telemetry.armed.side_effect = (
        lambda: stream(False)
    )

    system.telemetry.in_air.side_effect = (
        lambda: stream(False)
    )

    system.telemetry.flight_mode.side_effect = (
        lambda: stream("HOLD")
    )

    return system


def make_connection(instance_id=0):

    system = make_system()

    factory = MagicMock(return_value=system)

    connection = PX4Connection(
        instance_id=instance_id,
        system_factory=factory
    )

    return connection, system, factory


@pytest.mark.parametrize("instance_id", [0, 1, 2])
def test_instance_port_assignment(instance_id):

    connection = PX4Connection(
        instance_id=instance_id
    )

    assert connection.udp_port == 14540 + instance_id
    assert connection.grpc_port == 50051 + instance_id

    assert (
        connection.vehicle_name
        == f"x500_{instance_id}"
    )


@pytest.mark.parametrize(
    "instance_id",
    [-1, 3, True, 1.5, "1", None]
)
def test_invalid_instance_id(instance_id):

    with pytest.raises(ValueError):

        PX4Connection(instance_id=instance_id)


@pytest.mark.parametrize(
    "timeout",
    [0, -1, True, "30", float("nan"), float("inf")]
)
def test_invalid_connection_timeout(timeout):

    with pytest.raises(ValueError):

        PX4Connection(connection_timeout=timeout)


def test_initial_connection_state():

    connection = PX4Connection()

    assert not connection.connected
    assert connection.system is None


def test_connect_success():

    connection, system, factory = make_connection(1)

    result = asyncio.run(connection.connect())

    assert result["success"]
    assert connection.connected

    factory.assert_called_once_with(port=50052)

    system.connect.assert_awaited_once_with(
        system_address="udpin://127.0.0.1:14541"
    )


def test_connection_failure_cleanup():

    connection, system, _ = make_connection()

    system.connect.side_effect = RuntimeError(
        "Controlled connection failure"
    )

    with pytest.raises(RuntimeError):

        asyncio.run(connection.connect())

    assert not connection.connected
    assert connection.system is None

    system._stop_mavsdk_server.assert_called_once()


def test_connection_stream_ends():

    connection, system, _ = make_connection()

    system.core.connection_state.side_effect = (
        lambda: stream(
            SimpleNamespace(is_connected=False)
        )
    )

    with pytest.raises(ConnectionError):

        asyncio.run(connection.connect())

    assert not connection.connected


def test_duplicate_connection_rejected():

    connection, _, _ = make_connection()

    async def scenario():

        await connection.connect()

        try:

            with pytest.raises(RuntimeError):

                await connection.connect()

        finally:

            await connection.close()

    asyncio.run(scenario())


def test_telemetry_requires_connection():

    connection = PX4Connection()

    with pytest.raises(RuntimeError):

        asyncio.run(connection.get_health())


def test_health_telemetry():

    connection, _, _ = make_connection()

    async def scenario():

        async with connection:

            health = await connection.get_health()

            assert all(health.values())

    asyncio.run(scenario())


def test_global_position_telemetry():

    connection, _, _ = make_connection()

    async def scenario():

        async with connection:

            position = (
                await connection.get_global_position()
            )

            assert position["latitude_deg"] == 47.0
            assert position["longitude_deg"] == 8.0
            assert position["absolute_altitude_m"] == 500.0

    asyncio.run(scenario())


def test_local_position_telemetry():

    connection, _, _ = make_connection()

    async def scenario():

        async with connection:

            result = await connection.get_local_position()

            assert result["position"] == {
                "north_m": 1.0,
                "east_m": 2.0,
                "down_m": -3.0
            }

            assert result["velocity"]["north_m_s"] == 0.1

    asyncio.run(scenario())


def test_flight_state_telemetry():

    connection, _, _ = make_connection()

    async def scenario():

        async with connection:

            state = await connection.get_flight_state()

            assert not state["armed"]
            assert not state["in_air"]
            assert state["flight_mode"] == "HOLD"

    asyncio.run(scenario())


def test_complete_telemetry_snapshot():

    connection, _, _ = make_connection(2)

    async def scenario():

        async with connection:

            snapshot = await connection.get_snapshot()

            assert snapshot["vehicle_name"] == "x500_2"
            assert snapshot["instance_id"] == 2

            assert "health" in snapshot
            assert "global_position" in snapshot
            assert "local_position" in snapshot
            assert "velocity" in snapshot
            assert "flight_state" in snapshot
            assert snapshot["timestamp"] > 0

    asyncio.run(scenario())


def test_wait_until_ready():

    connection, _, _ = make_connection()

    async def scenario():

        async with connection:

            health = await connection.wait_until_ready()

            assert all(health.values())

    asyncio.run(scenario())


def test_telemetry_timeout():

    connection, system, _ = make_connection()

    connection.telemetry_timeout = 0.01

    async def delayed_stream():

        await asyncio.sleep(1)

        yield SimpleNamespace()

    system.telemetry.health.side_effect = delayed_stream

    async def scenario():

        async with connection:

            with pytest.raises(TimeoutError):

                await connection.get_health()

    asyncio.run(scenario())


def test_close_connection():

    connection, system, _ = make_connection()

    async def scenario():

        await connection.connect()
        await connection.close()

        assert not connection.connected
        assert connection.system is None

    asyncio.run(scenario())

    system._stop_mavsdk_server.assert_called_once()


def test_close_is_idempotent():

    connection, system, _ = make_connection()

    async def scenario():

        await connection.connect()

        await connection.close()
        await connection.close()

    asyncio.run(scenario())

    system._stop_mavsdk_server.assert_called_once()


def test_context_manager_cleanup():

    connection, system, _ = make_connection()

    async def scenario():

        async with connection:

            assert connection.connected

        assert not connection.connected

    asyncio.run(scenario())

    system._stop_mavsdk_server.assert_called_once()


def test_context_manager_cleanup_after_error():

    connection, system, _ = make_connection()

    async def scenario():

        with pytest.raises(ValueError):

            async with connection:

                raise ValueError("Controlled failure")

        assert not connection.connected

    asyncio.run(scenario())

    system._stop_mavsdk_server.assert_called_once()


def test_three_independent_connections():

    connections = [
        make_connection(i)[0]
        for i in range(3)
    ]

    async def scenario():

        try:

            results = await asyncio.gather(
                *[
                    connection.connect()
                    for connection in connections
                ]
            )

            assert all(
                result["success"]
                for result in results
            )

            assert len({
                result["udp_port"]
                for result in results
            }) == 3

            assert len({
                result["grpc_port"]
                for result in results
            }) == 3

            snapshots = await asyncio.gather(
                *[
                    connection.get_snapshot()
                    for connection in connections
                ]
            )

            assert [
                snapshot["vehicle_name"]
                for snapshot in snapshots
            ] == [
                "x500_0",
                "x500_1",
                "x500_2"
            ]

        finally:

            await asyncio.gather(
                *[
                    connection.close()
                    for connection in connections
                ]
            )

    asyncio.run(scenario())
