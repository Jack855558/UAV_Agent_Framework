
from unittest.mock import MagicMock

import pytest

from agent.loop import AgentLoop


def make_verification(success=True):

    return {
        "success": success,
        "stage": "verification",
        
        "checks": {
            "world": {
                "success": True,
                "expected": "test_world",
                "actual": "test_world"
            },
            "vehicle_count": {
                "success": True,
                "expected": 1,
                "actual": 1,
                "vehicles": ["x500_0"]
            },
            "px4_sensors": {
                "success": success
            }
        },
        "failed_checks": (
            [] if success else ["px4_sensors"]
        ),
        "message": (
            "Simulation verification passed."
            if success
            else "Simulation verification failed."
        )
    }


def make_agent(
    verification_success=True,
    startup_success=True,
    initialization_success=True
):

    agent = AgentLoop(
        simulation_mode="uav",
        max_iterations=1
    )

    agent.uav_simulation_tool.execute = MagicMock(
        return_value={
            "success": startup_success,
            "stage": "startup",
            "world_name": "test_world",
            "message": (
                "Simulation started."
                if startup_success
                else "Startup failed."
            )
        }
    )

    agent.uav_simulation_tool.wait_for_initialization = (
        MagicMock(
            return_value={
                "success": initialization_success,
                "stage": "initialization",
                "elapsed_seconds": 20.0,
                "message": (
                    "Initialization completed."
                    if initialization_success
                    else "Initialization failed."
                )
            }
        )
    )

    agent.uav_simulation_tool.verify = MagicMock(
        return_value=make_verification(
            verification_success
        )
    )

    agent.uav_simulation_tool.stop = MagicMock()

    return agent


def test_uav_verification_calls_correct_tool():

    agent = make_agent()

    agent.verify_uav_simulation("test_world")

    agent.uav_simulation_tool.verify.assert_called_once_with(
        expected_world="test_world"
    )


def test_uav_verification_success():

    agent = make_agent()

    result = agent.verify_uav_simulation(
        "test_world"
    )

    assert result["success"] is True


def test_uav_verification_failure():

    agent = make_agent(
        verification_success=False
    )

    result = agent.verify_uav_simulation(
        "test_world"
    )

    assert result["success"] is False


def test_uav_verification_stores_result():

    agent = make_agent()

    result = agent.verify_uav_simulation(
        "test_world"
    )

    assert agent.last_verification == result


def test_uav_verification_preserves_checks():

    agent = make_agent()

    result = agent.verify_uav_simulation(
        "test_world"
    )

    assert result["checks"] == (
        make_verification()["checks"]
    )


def test_uav_verification_preserves_failed_checks():

    agent = make_agent(
        verification_success=False
    )

    result = agent.verify_uav_simulation(
        "test_world"
    )

    assert result["failed_checks"] == [
        "px4_sensors"
    ]


def test_uav_verification_rejects_mock_mode():

    agent = AgentLoop(
        simulation_mode="mock"
    )

    with pytest.raises(
        ValueError,
        match="requires UAV simulation mode"
    ):

        agent.verify_uav_simulation(
            "test_world"
        )


def test_uav_verification_rejects_real_mode():

    agent = AgentLoop(
        simulation_mode="real"
    )

    with pytest.raises(
        ValueError,
        match="requires UAV simulation mode"
    ):

        agent.verify_uav_simulation(
            "test_world"
        )


def test_agent_run_verifies_uav_simulation():

    agent = make_agent()

    result = agent.run(
        "Create a UAV simulation."
    )

    assert result["success"] is True

    agent.uav_simulation_tool.verify.assert_called_once_with(
        expected_world="test_world"
    )


def test_agent_run_preserves_verification_evidence():

    agent = make_agent()

    result = agent.run(
        "Create a UAV simulation."
    )

    assert result["verification"] == (
        make_verification()
    )

    assert result["history"][0]["verification"] == (
        make_verification()
    )


def test_agent_run_rejects_failed_verification():

    agent = make_agent(
        verification_success=False
    )

    result = agent.run(
        "Create a UAV simulation."
    )

    assert result["success"] is False

    assert result["verification"]["success"] is False

    assert result["verification"]["failed_checks"] == [
        "px4_sensors"
    ]


def test_agent_run_skips_verification_after_startup_failure():

    agent = make_agent(
        startup_success=False
    )

    result = agent.run(
        "Create a UAV simulation."
    )

    assert result["success"] is False

    assert result["verification"]["skipped"] is True

    agent.uav_simulation_tool.verify.assert_not_called()

    agent.uav_simulation_tool.wait_for_initialization.assert_not_called()


def test_agent_run_skips_verification_after_initialization_failure():

    agent = make_agent(
        initialization_success=False
    )

    result = agent.run(
        "Create a UAV simulation."
    )

    assert result["success"] is False

    assert result["verification"]["skipped"] is True

    assert result["observation"]["startup"]["success"] is True

    assert result["observation"]["initialization"]["success"] is False

    agent.uav_simulation_tool.verify.assert_not_called()


def test_agent_run_cleans_up_failed_verification():

    agent = make_agent(
        verification_success=False
    )

    result = agent.run(
        "Create a UAV simulation."
    )

    assert result["success"] is False

    # Initial cleanup and cleanup after failure.
    assert agent.uav_simulation_tool.stop.call_count == 2
