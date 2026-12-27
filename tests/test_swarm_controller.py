
import asyncio

from unittest.mock import (
    AsyncMock,
    MagicMock
)

import pytest

from simulation.flight.swarm_controller import (
    SwarmController
)


def build_connection(instance_id):

    connection = MagicMock()

    connection.instance_id = instance_id

    connection.vehicle_name = (
        f"x500_{instance_id}"
    )

    connection.connected = False

    connection.system = None

    connection.connect = AsyncMock(
        return_value={"success": True}
    )

    connection.wait_until_ready = AsyncMock(
        return_value={
            "armable": True
        }
    )

    connection.get_snapshot = AsyncMock(
        return_value={
            "vehicle_name": connection.vehicle_name
        }
    )

    connection.close = AsyncMock()

    return connection


@pytest.fixture
def connections():

    return [
        build_connection(index)
        for index in range(3)
    ]


@pytest.fixture
def swarm(connections):

    return SwarmController(connections)


@pytest.mark.parametrize(
    "count",
    [2, 3]
)
def test_valid_swarm_size(count):

    connections = [
        build_connection(index)
        for index in range(count)
    ]

    swarm = SwarmController(connections)

    assert len(swarm.connections) == count


@pytest.mark.parametrize(
    "count",
    [0, 1, 4, 5]
)
def test_invalid_swarm_size(count):

    connections = [
        build_connection(index)
        for index in range(count)
    ]

    with pytest.raises(ValueError):

        SwarmController(connections)


@pytest.mark.parametrize(
    "value",
    [None, {}, "connections", 3]
)
def test_invalid_connection_collection(value):

    with pytest.raises(ValueError):

        SwarmController(value)


def test_duplicate_instance_ids():

    connections = [
        build_connection(0),
        build_connection(0)
    ]

    with pytest.raises(
        ValueError,
        match="Duplicate PX4 instance"
    ):

        SwarmController(connections)


def test_duplicate_vehicle_names():

    connections = [
        build_connection(0),
        build_connection(1)
    ]

    connections[1].vehicle_name = "x500_0"

    with pytest.raises(
        ValueError,
        match="Duplicate vehicle"
    ):

        SwarmController(connections)


def test_successful_concurrent_execution(swarm):

    async def operation(connection):

        return {
            "success": True,
            "instance": connection.instance_id
        }

    result = asyncio.run(
        swarm.execute_concurrently(operation)
    )

    assert result["success"]

    assert result["vehicle_count"] == 3

    assert result["successful_vehicles"] == 3

    assert result["failed_vehicles"] == 0


def test_individual_failure_preserved(swarm):

    async def operation(connection):

        return {
            "success": (
                connection.instance_id != 1
            )
        }

    result = asyncio.run(
        swarm.execute_concurrently(operation)
    )

    assert not result["success"]

    assert result["successful_vehicles"] == 2

    assert result["failed_vehicles"] == 1

    assert not result["vehicles"][1]["success"]


def test_individual_exception_preserved(swarm):

    async def operation(connection):

        if connection.instance_id == 1:

            raise RuntimeError(
                "Controlled UAV failure"
            )

        return {"success": True}

    result = asyncio.run(
        swarm.execute_concurrently(operation)
    )

    assert not result["success"]

    assert result["successful_vehicles"] == 2

    assert "Controlled UAV failure" in (
        result["vehicles"][1]["error"]
    )


def test_all_vehicles_fail(swarm):

    async def operation(connection):

        return {"success": False}

    result = asyncio.run(
        swarm.execute_concurrently(operation)
    )

    assert not result["success"]

    assert result["failed_vehicles"] == 3


def test_invalid_operation_result(swarm):

    async def operation(connection):

        return None

    result = asyncio.run(
        swarm.execute_concurrently(operation)
    )

    assert not result["success"]

    assert result["failed_vehicles"] == 3


def test_concurrent_execution_barrier(swarm):

    async def experiment():

        started = set()

        all_started = asyncio.Event()

        async def operation(connection):

            started.add(
                connection.instance_id
            )

            if len(started) == 3:

                all_started.set()

            await asyncio.wait_for(
                all_started.wait(),
                timeout=1.0
            )

            return {"success": True}

        return await swarm.execute_concurrently(
            operation
        )

    result = asyncio.run(experiment())

    assert result["success"]


def test_result_order_preserved(swarm):

    async def operation(connection):

        await asyncio.sleep(
            (2 - connection.instance_id) * 0.001
        )

        return {"success": True}

    result = asyncio.run(
        swarm.execute_concurrently(operation)
    )

    assert [
        vehicle["instance_id"]
        for vehicle in result["vehicles"]
    ] == [0, 1, 2]


def test_execution_duration_recorded(swarm):

    async def operation(connection):

        return {"success": True}

    result = asyncio.run(
        swarm.execute_concurrently(operation)
    )

    assert result["execution_seconds"] >= 0

    assert all(
        vehicle["execution_seconds"] >= 0
        for vehicle in result["vehicles"]
    )


def test_connect_all(swarm, connections):

    result = asyncio.run(
        swarm.connect_all()
    )

    assert result["success"]

    for connection in connections:

        connection.connect.assert_awaited_once()


def test_connection_failure(swarm, connections):

    connections[1].connect.side_effect = (
        ConnectionError("Connection failed")
    )

    result = asyncio.run(
        swarm.connect_all()
    )

    assert not result["success"]

    assert result["successful_vehicles"] == 2


def test_wait_until_ready(swarm, connections):

    result = asyncio.run(
        swarm.wait_until_ready(timeout=30)
    )

    assert result["success"]

    for connection in connections:

        connection.wait_until_ready.assert_awaited_once_with(
            timeout=30
        )


def test_readiness_failure(swarm, connections):

    connections[2].wait_until_ready.side_effect = (
        TimeoutError("Not ready")
    )

    result = asyncio.run(
        swarm.wait_until_ready()
    )

    assert not result["success"]

    assert result["failed_vehicles"] == 1


def test_collect_snapshots(swarm):

    result = asyncio.run(
        swarm.collect_snapshots()
    )

    assert result["success"]

    assert len(result["vehicles"]) == 3

    for index, vehicle in enumerate(
        result["vehicles"]
    ):

        snapshot = vehicle["result"]["snapshot"]

        assert snapshot["vehicle_name"] == (
            f"x500_{index}"
        )


def test_snapshot_failure(swarm, connections):

    connections[0].get_snapshot.side_effect = (
        RuntimeError("Telemetry unavailable")
    )

    result = asyncio.run(
        swarm.collect_snapshots()
    )

    assert not result["success"]

    assert result["successful_vehicles"] == 2


def test_close_all(swarm, connections):

    result = asyncio.run(
        swarm.close_all()
    )

    assert result["success"]

    for connection in connections:

        connection.close.assert_awaited_once()


def test_cleanup_failure(swarm, connections):

    connections[1].close.side_effect = (
        RuntimeError("Cleanup failed")
    )

    result = asyncio.run(
        swarm.close_all()
    )

    assert not result["success"]

    assert result["successful_vehicles"] == 2

    for connection in connections:

        connection.close.assert_awaited_once()


def test_connection_still_active_after_close(
    swarm,
    connections
):

    connections[1].connected = True

    result = asyncio.run(
        swarm.close_all()
    )

    assert not result["success"]

    assert result["failed_vehicles"] == 1


def test_system_reference_remains_after_close(
    swarm,
    connections
):

    connections[1].system = MagicMock()

    result = asyncio.run(
        swarm.close_all()
    )

    assert not result["success"]


def test_nonboolean_success_rejected(swarm):

    async def operation(connection):

        return {"success": 1}

    result = asyncio.run(
        swarm.execute_concurrently(operation)
    )

    assert not result["success"]
