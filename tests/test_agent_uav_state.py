
from unittest.mock import MagicMock

import pytest

from agent.loop import AgentLoop
from simulation.state import SimulationState


def make_verification(
    world_name="security_lab",
    vehicles=None,
    success=True
):

    if vehicles is None:

        vehicles = ["x500_0"]

    return {
        "success": success,
        "stage": "verification",
        "checks": {
            "world": {
                "success": True,
                "actual": world_name
            },
            "vehicle_count": {
                "success": True,
                "actual": len(vehicles),
                "vehicles": vehicles
            }
        },
        "failed_checks": [],
        "message": "Verification result."
    }


def make_state():

    state = SimulationState()

    state.create_world("security_lab")

    return state


def test_state_sets_vehicles():

    state = make_state()

    state.set_vehicles(["x500_0"])

    assert state.vehicles == ["x500_0"]


def test_state_supports_multiple_vehicles():

    state = make_state()

    state.set_vehicles([
        "x500_0",
        "x500_1"
    ])

    assert len(state.vehicles) == 2


def test_state_copies_vehicle_list():

    state = make_state()

    vehicles = ["x500_0"]

    state.set_vehicles(vehicles)

    vehicles.append("x500_1")

    assert state.vehicles == ["x500_0"]


def test_state_rejects_invalid_vehicle_list():

    state = make_state()

    with pytest.raises(ValueError):

        state.set_vehicles("x500_0")


def test_state_rejects_empty_vehicle_name():

    state = make_state()

    with pytest.raises(ValueError):

        state.set_vehicles([""])


def test_state_rejects_non_string_vehicle_name():

    state = make_state()

    with pytest.raises(ValueError):

        state.set_vehicles([123])


def test_state_rejects_duplicate_vehicles():

    state = make_state()

    with pytest.raises(ValueError):

        state.set_vehicles([
            "x500_0",
            "x500_0"
        ])


def test_state_requires_world_before_vehicles():

    state = SimulationState()

    with pytest.raises(ValueError):

        state.set_vehicles(["x500_0"])


def test_uav_state_records_verified_world():

    agent = AgentLoop(simulation_mode="uav")

    agent.synchronize_uav_state(
        make_verification()
    )

    assert agent.simulation_state.world_name == (
        "security_lab"
    )


def test_uav_state_records_verified_vehicles():

    agent = AgentLoop(simulation_mode="uav")

    agent.synchronize_uav_state(
        make_verification()
    )

    assert agent.simulation_state.vehicles == [
        "x500_0"
    ]


def test_uav_state_marks_verified_simulation_running():

    agent = AgentLoop(simulation_mode="uav")

    agent.synchronize_uav_state(
        make_verification()
    )

    assert agent.simulation_state.running is True


def test_uav_state_uses_observed_vehicle_names():

    agent = AgentLoop(simulation_mode="uav")

    agent.synchronize_uav_state(
        make_verification(
            vehicles=["x500_7"]
        )
    )

    assert agent.simulation_state.vehicles == [
        "x500_7"
    ]


def test_uav_state_replaces_previous_world():

    agent = AgentLoop(simulation_mode="uav")

    agent.synchronize_uav_state(
        make_verification(
            world_name="first_world"
        )
    )

    agent.synchronize_uav_state(
        make_verification(
            world_name="second_world"
        )
    )

    assert agent.simulation_state.world_name == (
        "second_world"
    )


def test_uav_state_resets_after_failed_verification():

    agent = AgentLoop(simulation_mode="uav")

    agent.synchronize_uav_state(
        make_verification()
    )

    agent.synchronize_uav_state({
        "success": False
    })

    assert agent.simulation_state.get_state() == {
        "world_name": None,
        "vehicles": [],
        "running": False
    }


def test_uav_state_rejects_missing_world_evidence():

    agent = AgentLoop(simulation_mode="uav")

    verification = make_verification()

    del verification["checks"]["world"]

    with pytest.raises(ValueError):

        agent.synchronize_uav_state(
            verification
        )


def test_uav_state_rejects_missing_vehicle_evidence():

    agent = AgentLoop(simulation_mode="uav")

    verification = make_verification()

    del verification["checks"]["vehicle_count"]

    with pytest.raises(ValueError):

        agent.synchronize_uav_state(
            verification
        )


def test_uav_state_rejects_inconsistent_vehicle_count():

    agent = AgentLoop(simulation_mode="uav")

    verification = make_verification()

    verification["checks"]["vehicle_count"]["actual"] = 3

    with pytest.raises(ValueError):

        agent.synchronize_uav_state(
            verification
        )

    assert agent.simulation_state.running is False


def test_uav_verification_synchronizes_state():

    agent = AgentLoop(simulation_mode="uav")

    agent.uav_simulation_tool.verify = MagicMock(
        return_value=make_verification()
    )

    result = agent.verify_uav_simulation(
        "security_lab"
    )

    assert result["success"] is True

    assert agent.simulation_state.get_state() == {
        "world_name": "security_lab",
        "vehicles": ["x500_0"],
        "running": True
    }


def test_uav_verification_rejects_invalid_state_evidence():

    agent = AgentLoop(simulation_mode="uav")

    verification = make_verification()

    del verification["checks"]["vehicle_count"]

    agent.uav_simulation_tool.verify = MagicMock(
        return_value=verification
    )

    result = agent.verify_uav_simulation(
        "security_lab"
    )

    assert result["success"] is False

    assert "state_synchronization" in (
        result["failed_checks"]
    )

    assert agent.simulation_state.running is False

    assert agent.last_verification == result


def test_uav_cleanup_preserves_last_verified_information():

    agent = AgentLoop(simulation_mode="uav")

    agent.synchronize_uav_state(
        make_verification()
    )

    agent.uav_simulation_tool.stop = MagicMock()

    agent.cleanup_simulation()

    assert agent.simulation_state.get_state() == {
        "world_name": "security_lab",
        "vehicles": ["x500_0"],
        "running": False
    }
