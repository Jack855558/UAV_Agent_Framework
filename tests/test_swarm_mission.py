
import asyncio
import json

from unittest.mock import (
    AsyncMock,
    MagicMock,
    patch
)

import pytest

from experiments.run_swarm_mission import (
    CONFIGURATION,
    build_vehicle_configuration,
    prepare_vehicle,
    execute_vehicle_mission,
    summarize_missions,
    save_results,
    main
)


MODULE = "experiments.run_swarm_mission"


@pytest.fixture
def connection():

    connection = MagicMock()

    connection.instance_id = 1

    connection.vehicle_name = "x500_1"

    return connection


def observation(north=0, armed=False):

    return {
        "px4_position": {
            "north_m": north,
            "east_m": 0,
            "down_m": 0
        },
        "gazebo_position": {
            "x": 5,
            "y": north,
            "z": 0
        },
        "flight_state": {
            "armed": armed,
            "in_air": False
        }
    }


@pytest.fixture
def vehicle_results():

    return {
        "success": False,
        "stages": {},
        "baseline": observation()
    }


def test_vehicle_configuration(connection):

    result = build_vehicle_configuration(
        CONFIGURATION,
        connection
    )

    assert result["vehicle_name"] == "x500_1"

    assert result["instance_id"] == 1

    assert result["vehicle_count"] == 1

    assert result["target_altitude_m"] == 5.0


def test_shared_configuration_not_modified(connection):

    original = CONFIGURATION.copy()

    build_vehicle_configuration(
        CONFIGURATION,
        connection
    )

    assert CONFIGURATION == original


@pytest.mark.parametrize(
    "outcomes, expected_count, expected_rate",
    [
        ([True, True, True], 3, 1.0),
        ([True, False, True], 2, 2 / 3),
        ([False, True, False], 1, 1 / 3),
        ([False, False, False], 0, 0.0),
        ([], 0, 0.0)
    ]
)
def test_mission_summary(
    outcomes,
    expected_count,
    expected_rate
):

    vehicles = {
        f"x500_{index}": {
            "success": outcome
        }
        for index, outcome in enumerate(outcomes)
    }

    result = summarize_missions(vehicles)

    assert result["successful_vehicles"] == (
        expected_count
    )

    assert result["completion_rate"] == pytest.approx(
        expected_rate
    )

    assert result["success"] == (
        bool(outcomes) and all(outcomes)
    )


def test_summary_rejects_nonboolean_success():

    result = summarize_missions({
        "x500_0": {"success": 1}
    })

    assert not result["success"]


def test_successful_vehicle_preparation(
    connection,
    vehicle_results
):

    configuration = {
        **CONFIGURATION,
        "observation_duration_seconds": 0.01
    }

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

        result = asyncio.run(
            prepare_vehicle(
                connection,
                MagicMock(),
                configuration,
                vehicle_results
            )
        )

    assert result["success"]

    assert vehicle_results["stages"][
        "stationary_verification"
    ]["success"]


def test_failed_preflight(
    connection,
    vehicle_results
):

    with (
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            return_value={"success": False}
        ),
        patch(
            f"{MODULE}.collect_observation",
            new_callable=AsyncMock
        ) as collect
    ):

        with pytest.raises(
            RuntimeError,
            match="preflight failed"
        ):

            asyncio.run(
                prepare_vehicle(
                    connection,
                    MagicMock(),
                    CONFIGURATION,
                    vehicle_results
                )
            )

    collect.assert_not_awaited()


@pytest.mark.parametrize(
    "sample",
    [
        observation(north=2),
        observation(armed=True)
    ]
)
def test_failed_stationary_verification(
    connection,
    vehicle_results,
    sample
):

    configuration = {
        **CONFIGURATION,
        "observation_duration_seconds": 0.01
    }

    with (
        patch(
            f"{MODULE}.wait_for_verification",
            new_callable=AsyncMock,
            return_value={"success": True}
        ),
        patch(
            f"{MODULE}.collect_observation",
            new_callable=AsyncMock,
            side_effect=[
                observation(),
                sample,
                sample
            ]
        )
    ):

        with pytest.raises(
            RuntimeError,
            match="stationary verification failed"
        ):

            asyncio.run(
                prepare_vehicle(
                    connection,
                    MagicMock(),
                    configuration,
                    vehicle_results
                )
            )


def test_successful_vehicle_mission(
    connection,
    vehicle_results
):

    with patch(
        f"{MODULE}.execute_flight_mission",
        new_callable=AsyncMock,
        return_value={"success": True}
    ) as mission:

        result = asyncio.run(
            execute_vehicle_mission(
                connection,
                MagicMock(),
                CONFIGURATION,
                vehicle_results
            )
        )

    assert result["success"]

    assert vehicle_results["success"]

    assert vehicle_results[
        "mission_duration_seconds"
    ] >= 0

    mission.assert_awaited_once()


def test_failed_vehicle_mission(
    connection,
    vehicle_results
):

    with patch(
        f"{MODULE}.execute_flight_mission",
        new_callable=AsyncMock,
        return_value={"success": False}
    ):

        with pytest.raises(RuntimeError):

            asyncio.run(
                execute_vehicle_mission(
                    connection,
                    MagicMock(),
                    CONFIGURATION,
                    vehicle_results
                )
            )

    assert not vehicle_results["success"]

    assert vehicle_results["error"] is not None


def test_vehicle_exception_preserved(
    connection,
    vehicle_results
):

    with patch(
        f"{MODULE}.execute_flight_mission",
        new_callable=AsyncMock,
        side_effect=RuntimeError("Flight failure")
    ):

        with pytest.raises(
            RuntimeError,
            match="Flight failure"
        ):

            asyncio.run(
                execute_vehicle_mission(
                    connection,
                    MagicMock(),
                    CONFIGURATION,
                    vehicle_results
                )
            )

    assert "Flight failure" in vehicle_results["error"]

    assert "mission_finished_at" in vehicle_results


def test_save_results(tmp_path, monkeypatch):

    monkeypatch.chdir(tmp_path)

    results = {
        "success": True,
        "vehicles": {}
    }

    path = save_results(results)

    assert path.exists()

    assert path.name.startswith("swarm_mission_")

    with path.open() as file:

        assert json.load(file) == results


@pytest.fixture
def runner_context():

    coordinator = MagicMock()

    coordinator.start_swarm.return_value = {
        "success": True
    }

    coordinator.verify_swarm.return_value = {
        "success": True
    }

    coordinator.get_swarm_status.return_value = {
        "partition": "test_partition"
    }

    coordinator.is_running.return_value = False

    swarm = MagicMock()

    swarm.connect_all = AsyncMock(
        return_value={"success": True}
    )

    swarm.wait_until_ready = AsyncMock(
        return_value={"success": True}
    )

    swarm.close_all = AsyncMock(
        return_value={"success": True}
    )

    async def concurrent(operation):

        connections = []

        for index in range(3):

            connection = MagicMock()

            connection.instance_id = index

            connection.vehicle_name = f"x500_{index}"

            connections.append(connection)

        outcomes = await asyncio.gather(
            *[
                operation(connection)
                for connection in connections
            ]
        )

        return {
            "success": all(
                result["success"]
                for result in outcomes
            )
        }

    swarm.execute_concurrently = AsyncMock(
        side_effect=concurrent
    )

    return coordinator, swarm


def run_main(context):

    coordinator, swarm = context

    async def prepare(
        connection,
        gazebo,
        config,
        results
    ):

        return {"success": True}

    async def mission(
        connection,
        gazebo,
        config,
        results
    ):

        results["success"] = True

        return {"success": True}

    with (
        patch(
            f"{MODULE}.SimulationCoordinator",
            return_value=coordinator
        ),
        patch(
            f"{MODULE}.SwarmController",
            return_value=swarm
        ),
        patch(
            f"{MODULE}.get_mavsdk_processes",
            return_value=set()
        ),
        patch(
            f"{MODULE}.prepare_vehicle",
            side_effect=prepare
        ),
        patch(
            f"{MODULE}.execute_vehicle_mission",
            side_effect=mission
        ),
        patch(
            f"{MODULE}.save_results"
        ) as save
    ):

        success = asyncio.run(main())

        results = save.call_args.args[0]

    return success, results


def test_successful_swarm_lifecycle(runner_context):

    coordinator, swarm = runner_context

    success, results = run_main(runner_context)

    assert success

    assert results["summary"][
        "successful_vehicles"
    ] == 3

    assert results["cleanup_success"]

    assert swarm.execute_concurrently.await_count == 2

    swarm.close_all.assert_awaited_once()

    coordinator.stop.assert_called_once()


def test_startup_failure_prevents_flight(
    runner_context
):

    coordinator, swarm = runner_context

    coordinator.start_swarm.return_value = {
        "success": False
    }

    success, results = run_main(runner_context)

    assert not success

    swarm.execute_concurrently.assert_not_awaited()

    swarm.close_all.assert_awaited_once()

    coordinator.stop.assert_called_once()


def test_connection_failure_prevents_flight(
    runner_context
):

    coordinator, swarm = runner_context

    swarm.connect_all.return_value = {
        "success": False
    }

    success, results = run_main(runner_context)

    assert not success

    swarm.execute_concurrently.assert_not_awaited()

    assert results["cleanup_success"]


def test_preparation_failure_prevents_flight(
    runner_context
):

    coordinator, swarm = runner_context

    swarm.execute_concurrently.side_effect = None

    swarm.execute_concurrently.return_value = {
        "success": False
    }

    success, results = run_main(runner_context)

    assert not success

    assert swarm.execute_concurrently.await_count == 1

    assert "missions" not in results["stages"]


def test_cleanup_failure_invalidates_run(
    runner_context
):

    coordinator, swarm = runner_context

    swarm.close_all.return_value = {
        "success": False
    }

    success, results = run_main(runner_context)

    assert not success

    assert not results["cleanup_success"]

    assert results["summary"][
        "successful_vehicles"
    ] == 3
