
from unittest.mock import Mock, patch

from simulation.defenses.registry import DefenseRegistry

from simulation.flight.cooperative_mission import (
    CooperativeMission
)

from verification.defense_verifier import (
    DefenseVerifier
)

from experiments.run_cooperative_mission import (
    build_configuration
)


def test_matching_defense_configuration():

    configuration = {
        "name": "none"
    }

    result = DefenseVerifier.verify_configuration(
        configuration,
        configuration
    )

    assert result["success"] is True

    assert result["mismatches"] == []


def test_detects_wrong_defense():

    result = DefenseVerifier.verify_configuration(
        {"name": "predictive"},
        {"name": "none"}
    )

    assert result["success"] is False

    assert result["mismatches"] == [
        {
            "parameter": "name",
            "expected": "predictive",
            "actual": "none"
        }
    ]


def test_detects_wrong_prediction_horizon():

    expected = {
        "name": "predictive",
        "max_prediction_seconds": 3.0
    }

    actual = {
        "name": "predictive",
        "max_prediction_seconds": 5.0
    }

    result = DefenseVerifier.verify_configuration(
        expected,
        actual
    )

    assert result["success"] is False

    assert result["mismatches"][0][
        "parameter"
    ] == "max_prediction_seconds"


def test_detects_missing_parameter():

    result = DefenseVerifier.verify_configuration(
        {
            "name": "predictive",
            "max_speed_m_s": 3.0
        },
        {
            "name": "predictive"
        }
    )

    assert result["success"] is False


def test_detects_unexpected_parameter():

    result = DefenseVerifier.verify_configuration(
        {"name": "none"},
        {
            "name": "none",
            "unexpected_parameter": 1
        }
    )

    assert result["success"] is False


def test_detects_multiple_mismatches():

    result = DefenseVerifier.verify_configuration(
        {
            "name": "predictive",
            "max_prediction_seconds": 3.0,
            "max_speed_m_s": 3.0
        },
        {
            "name": "predictive",
            "max_prediction_seconds": 5.0,
            "max_speed_m_s": 8.0
        }
    )

    assert result["success"] is False

    assert len(result["mismatches"]) == 2


def test_verifier_preserves_input_configuration():

    expected = {
        "name": "predictive"
    }

    actual = {
        "name": "none"
    }

    DefenseVerifier.verify_configuration(
        expected,
        actual
    )

    assert expected == {
        "name": "predictive"
    }

    assert actual == {
        "name": "none"
    }


def test_mission_forwards_defense_to_controller():

    configuration = build_configuration(
        defense="predictive"
    )

    defense = DefenseRegistry().create(
        configuration["defense_configuration"]
    )

    swarm = Mock()

    swarm.connections = []

    with patch(
        "simulation.flight.cooperative_mission."
        "CooperativeController"
    ) as controller_class:

        CooperativeMission(
            swarm=swarm,
            gazebo_verifier=Mock(),
            baselines={},
            configuration=configuration,
            defense=defense
        )

        arguments = (
            controller_class.call_args.kwargs
        )

        assert arguments["defense"] is defense


def test_requested_defense_reaches_real_controller():

    configuration = build_configuration(
        defense="predictive",
        max_prediction_seconds=2.0
    )

    defense = DefenseRegistry().create(
        configuration["defense_configuration"]
    )

    swarm = Mock()

    swarm.connections = []

    baselines = {}

    for index in range(3):

        name = f"x500_{index}"

        connection = Mock()

        connection.vehicle_name = name

        swarm.connections.append(connection)

        baselines[name] = {
            "px4_position": {
                "north_m": 0.0,
                "east_m": 0.0,
                "down_m": 0.0
            },
            "gazebo_position": {
                "x": index * 5.0,
                "y": 0.0,
                "z": 0.0
            }
        }

    with patch(
        "simulation.flight.cooperative_mission."
        "FlightController"
    ):

        mission = CooperativeMission(
            swarm=swarm,
            gazebo_verifier=Mock(),
            baselines=baselines,
            configuration=configuration,
            defense=defense
        )

    assert mission.cooperative.defense is defense

    result = DefenseVerifier.verify_configuration(
        configuration["defense_configuration"],
        mission.cooperative.defense.get_configuration()
    )

    assert result["success"] is True

    assert mission.cooperative.defense.name == (
        "predictive"
    )

    assert (
        mission.cooperative.defense
        .max_prediction_seconds == 2.0
    )

import asyncio

from unittest.mock import AsyncMock

from experiments.run_cooperative_mission import (
    execute_cooperative_mission
)


def make_executor_results():

    return {
        "vehicles": {
            f"x500_{index}": {
                "baseline": {},
                "stages": {}
            }
            for index in range(3)
        }
    }


def test_executor_rejects_wrong_runtime_defense():

    configuration = build_configuration(
        defense="predictive"
    )

    results = make_executor_results()

    with patch(
        "experiments.run_cooperative_mission."
        "CooperativeMission"
    ) as mission_class:

        mission = mission_class.return_value

        mission.cooperative.defense = (
            DefenseRegistry().create({
                "name": "none"
            })
        )

        mission.cooperative.formation.get_formation_offsets.return_value = {}

        mission.execute = AsyncMock(
            return_value={"success": True}
        )

        outcome = asyncio.run(
            execute_cooperative_mission(
                Mock(),
                Mock(),
                configuration,
                results
            )
        )

        mission.execute.assert_not_called()

    assert outcome["success"] is False

    recorded = results["cooperative_mission"]

    assert recorded["experiment_valid"] is False

    assert recorded["stages"][
        "defense_configuration_verification"
    ]["success"] is False


def test_executor_accepts_correct_runtime_defense():

    configuration = build_configuration(
        defense="predictive"
    )

    results = make_executor_results()

    with patch(
        "experiments.run_cooperative_mission."
        "CooperativeMission"
    ) as mission_class, patch(
        "experiments.run_cooperative_mission."
        "ScientificVerificationGate"
    ) as gate_class:

        mission = mission_class.return_value

        mission.cooperative.defense = (
            DefenseRegistry().create(
                configuration["defense_configuration"]
            )
        )

        mission.cooperative.formation.get_formation_offsets.return_value = {}

        mission.execute = AsyncMock(
            return_value={"success": True}
        )

        gate = gate_class.return_value

        gate.evaluate.return_value = {
            "success": True,
            "error": None
        }

        outcome = asyncio.run(
            execute_cooperative_mission(
                Mock(),
                Mock(),
                configuration,
                results
            )
        )

        mission.execute.assert_awaited_once()

        gate.evaluate.assert_called_once()

        arguments = gate.evaluate.call_args.kwargs

        assert arguments["defense_configuration"] == (
            configuration["defense_configuration"]
        )

    assert outcome["success"] is True

    stages = results["cooperative_mission"]["stages"]

    assert stages[
        "defense_configuration_verification"
    ]["success"] is True

    assert stages[
        "defense_configuration_post_verification"
    ]["success"] is True


def test_executor_rejects_wrong_defense_parameters():

    configuration = build_configuration(
        defense="predictive",
        max_prediction_seconds=3.0
    )

    results = make_executor_results()

    with patch(
        "experiments.run_cooperative_mission."
        "CooperativeMission"
    ) as mission_class:

        mission = mission_class.return_value

        mission.cooperative.defense = (
            DefenseRegistry().create({
                "name": "predictive",
                "max_prediction_seconds": 5.0
            })
        )

        mission.cooperative.formation.get_formation_offsets.return_value = {}

        mission.execute = AsyncMock()

        outcome = asyncio.run(
            execute_cooperative_mission(
                Mock(),
                Mock(),
                configuration,
                results
            )
        )

        mission.execute.assert_not_called()

    assert outcome["success"] is False

    verification = results[
        "cooperative_mission"
    ]["stages"][
        "defense_configuration_verification"
    ]

    assert verification["success"] is False

    assert any(
        mismatch["parameter"] == "max_prediction_seconds"
        for mismatch in verification["mismatches"]
    )