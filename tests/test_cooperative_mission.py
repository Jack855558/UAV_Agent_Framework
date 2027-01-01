
import asyncio
import json

from unittest.mock import (
    AsyncMock,
    MagicMock,
    patch
)

import pytest

from simulation.flight.swarm_controller import (
    SwarmController
)

from simulation.flight.cooperative_mission import (
    CooperativeMission
)

from experiments.run_cooperative_mission import (
    CONFIGURATION,
    execute_cooperative_mission,
    save_results
)


MODULE = "simulation.flight.cooperative_mission"


def position(north=0, east=0, down=0):

    return {
        "north_m": north,
        "east_m": east,
        "down_m": down
    }


@pytest.fixture
def mission():

    connections = []

    baselines = {}

    for index in range(3):

        name = f"x500_{index}"

        connection = MagicMock()

        connection.instance_id = index

        connection.vehicle_name = name

        connections.append(connection)

        baselines[name] = {
            "px4_position": position(),
            "gazebo_position": {
                "x": index * 5,
                "y": 0,
                "z": 0
            }
        }

    swarm = SwarmController(connections)

    mission = CooperativeMission(
        swarm,
        MagicMock(),
        baselines,
        CONFIGURATION
    )

    for name in mission.controllers:

        controller = MagicMock()

        controller.set_position_target = AsyncMock(
            return_value={"success": True}
        )

        mission.controllers[name] = controller

    mission.takeoff_vehicle = AsyncMock(
        return_value={"success": True}
    )

    mission.start_position_control = AsyncMock(
        return_value={"success": True}
    )

    mission.stop_position_control = AsyncMock(
        return_value={"success": True}
    )

    mission.land_vehicle = AsyncMock(
        return_value={"success": True}
    )

    mission.verify_destinations = AsyncMock(
        return_value={"success": True}
    )

    sample = {
        "elapsed_seconds": 1.0,
        "collection_seconds": 0.1,
        "formation": {
            "success": True,
            "checks": {
                "formation_accuracy": True,
                "minimum_separation": True
            },
            "minimum_separation_m": 5,
            "followers": {
                "x500_0": {
                    "formation_error_m": 0.1
                },
                "x500_2": {
                    "formation_error_m": 0.1
                }
            }
        },
        "follower_updates": {
            "x500_0": {"success": True},
            "x500_2": {"success": True}
        }
    }

    mission.cooperative.run = AsyncMock(
        return_value={
            "completed": True,
            "stop_reason": "duration_completed",
            "sample_count": 2,
            "samples": [sample, sample],
            "communication": {
                "delivery_rate": 1.0,
                "published_messages": 2,
                "attempted_deliveries": 4,
                "successful_deliveries": 4,
                "failed_deliveries": 0
            }
        }
    )

    channel = mission.cooperative.channel

    for _ in range(2):

        message = channel.publish_position(
            "x500_1",
            position()
        )

        for recipient in ("x500_0", "x500_2"):

            channel.deliver(
                message,
                recipient
            )

    return mission



def test_leader_identity(mission):

    assert mission.leader_name == "x500_1"


def test_leader_target(mission):

    result = asyncio.run(
        mission.command_leader()
    )

    assert result["success"]

    assert result["target"] == position(
        north=5,
        down=-5
    )


def test_only_leader_receives_destination(mission):

    asyncio.run(mission.command_leader())

    mission.controllers[
        "x500_1"
    ].set_position_target.assert_awaited_once()

    for name in ("x500_0", "x500_2"):

        mission.controllers[
            name
        ].set_position_target.assert_not_awaited()


def test_successful_cooperative_mission(mission):

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert outcome["success"]

    assert results["stages"][
        "healthy_baseline"
    ]["success"]

    assert results["metrics"][
        "formation_rmse_m"
    ] == pytest.approx(0.1)

    assert mission.land_vehicle.await_count == 3

    assert mission.stop_position_control.await_count == 3


def test_takeoff_failure_prevents_movement(mission):

    mission.takeoff_vehicle.return_value = {
        "success": False
    }

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    mission.start_position_control.assert_not_awaited()

    mission.cooperative.run.assert_not_awaited()

    assert mission.land_vehicle.await_count == 3


def test_offboard_failure_prevents_movement(mission):

    mission.start_position_control.return_value = {
        "success": False
    }

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    mission.cooperative.run.assert_not_awaited()

    assert mission.stop_position_control.await_count == 3

    assert mission.land_vehicle.await_count == 3


def test_leader_command_failure(mission):

    mission.controllers[
        "x500_1"
    ].set_position_target.return_value = {
        "success": False
    }

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    mission.cooperative.run.assert_not_awaited()

    assert mission.land_vehicle.await_count == 3


def test_cooperative_loop_exception(mission):

    mission.cooperative.run.side_effect = (
        RuntimeError("Telemetry failure")
    )

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    assert "Telemetry failure" in (
        results["mission_error"]
    )

    assert mission.land_vehicle.await_count == 3


def test_cooperative_loop_timeout(mission):

    mission.cooperative.run.side_effect = (
        TimeoutError("Control deadline exceeded")
    )

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    assert mission.land_vehicle.await_count == 3


def test_separation_abort_preserved(mission):

    control = mission.cooperative.run.return_value

    control["completed"] = False

    control["stop_reason"] = (
        "minimum_separation_violation"
    )

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    assert results["cooperative_control"][
        "stop_reason"
    ] == "minimum_separation_violation"

    assert mission.land_vehicle.await_count == 3


def test_destination_failure(mission):

    mission.verify_destinations.return_value = {
        "success": False
    }

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    assert not results["stages"][
        "healthy_baseline"
    ]["checks"]["destinations"]


def test_communication_failure(mission):

    mission.cooperative.run.return_value[
        "communication"
    ]["delivery_rate"] = 0.8

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    assert not results["stages"][
        "healthy_baseline"
    ]["checks"]["communication"]


def test_final_formation_failure(mission):

    mission.cooperative.run.return_value[
        "samples"
    ][-1]["formation"]["success"] = False

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    assert not results["stages"][
        "healthy_baseline"
    ]["checks"]["final_formation"]


def test_follower_command_failure(mission):

    mission.cooperative.run.return_value[
        "samples"
    ][0]["follower_updates"][
        "x500_0"
    ]["success"] = False

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    assert results["stages"][
        "healthy_baseline"
    ]["follower_command_failures"] > 0


def test_offboard_shutdown_failure(mission):

    mission.stop_position_control.return_value = {
        "success": False
    }

    outcome = asyncio.run(
        mission.execute({})
    )

    assert not outcome["success"]

    assert mission.land_vehicle.await_count == 3


def test_landing_failure(mission):

    mission.land_vehicle.return_value = {
        "success": False
    }

    results = {}

    outcome = asyncio.run(
        mission.execute(results)
    )

    assert not outcome["success"]

    assert not results["stages"]["landing"]["success"]


def test_partial_measurements_preserved(mission):

    mission.cooperative.samples.append({
        "sample": "partial"
    })

    mission.cooperative.run.side_effect = (
        RuntimeError("Interrupted")
    )

    results = {}

    asyncio.run(
        mission.execute(results)
    )

    assert results["partial_samples"] == [
        {"sample": "partial"}
    ]


def test_takeoff_phase_barrier(mission):

    completed = set()

    async def takeoff(connection):

        await asyncio.sleep(0.001)

        completed.add(connection.vehicle_name)

        return {"success": True}

    async def offboard(connection):

        assert len(completed) == 3

        return {"success": True}

    mission.takeoff_vehicle.side_effect = takeoff

    mission.start_position_control.side_effect = (
        offboard
    )

    outcome = asyncio.run(
        mission.execute({})
    )

    assert outcome["success"]


def test_cooperative_results_saved(
    tmp_path,
    monkeypatch
):

    monkeypatch.chdir(tmp_path)

    results = {
        "experiment": "cooperative_swarm_mission",
        "success": True
    }

    path = save_results(results)

    assert path.exists()

    assert path.name.startswith(
        "cooperative_mission_"
    )

    with path.open() as file:

        assert json.load(file) == results


def test_runner_configuration():

    assert CONFIGURATION["vehicle_count"] == 3

    assert CONFIGURATION["leader_name"] == "x500_1"

    assert CONFIGURATION[
        "communication_condition"
    ] == "healthy"

    assert CONFIGURATION["defense"] == "none"


def test_runner_integration(mission):

    results = {
        "vehicles": {
            name: {
                "baseline": baseline,
                "stages": {},
                "success": False
            }
            for name, baseline in (
                mission.baselines.items()
            )
        }
    }

    async def execute(output):

        vehicles = [
            {
                "vehicle_name": name,
                "success": True
            }
            for name in mission.baselines
        ]

        output["stages"]["destinations"] = {
            "success": True,
            "vehicles": vehicles
        }

        output["stages"]["landing"] = {
            "success": True,
            "vehicles": vehicles
        }

        output["experiment_valid"] = True

        return {"success": True}

    mission.execute = AsyncMock(
        side_effect=execute
    )

    with patch(
        "experiments.run_cooperative_mission."
        "CooperativeMission",
        return_value=mission
    ), patch(
        "experiments.run_cooperative_mission."
        "ScientificVerificationGate"
    ) as gate_class:

        gate = gate_class.return_value

        gate.evaluate.return_value = {
            "success": True,
            "error": None
        }

        outcome = asyncio.run(
            execute_cooperative_mission(
                mission.swarm,
                mission.gazebo_verifier,
                CONFIGURATION,
                results
            )
        )

        gate.evaluate.assert_called_once()

        mission.execute.assert_awaited_once()

    assert outcome["success"] is True

    for vehicle in results["vehicles"].values():

        assert vehicle["success"] is True

        assert vehicle["stages"][
            "destination"
        ]["success"] is True

        assert vehicle["stages"][
            "landing"
        ]["success"] is True
