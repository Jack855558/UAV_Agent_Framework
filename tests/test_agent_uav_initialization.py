
from unittest.mock import MagicMock

import pytest

from agent.loop import AgentLoop


UAV_ACTION = {
    "tool": "create_uav_simulation",
    "inputs": {
        "world_name": "security_lab"
    }
}


GAZEBO_ACTION = {
    "tool": "create_gazebo_world",
    "inputs": {
        "world_name": "security_lab"
    }
}


def make_startup_result():

    return {
        "success": True,
        "stage": "startup",
        "world_name": "security_lab",
        "gazebo_pid": 1001,
        "px4_pid": 1002,
        "message": "Simulation started."
    }


def make_initialization_result(success=True):

    return {
        "success": success,
        "stage": "initialization",
        "elapsed_seconds": 20.0 if success else 5.0,
        "message": (
            "Initialization waiting period completed."
            if success
            else "Simulation terminated during initialization."
        )
    }


def make_agent(initialization_success=True):

    agent = AgentLoop(
        simulation_mode="uav"
    )

    agent.uav_simulation_tool.wait_for_initialization = (
        MagicMock(
            return_value=make_initialization_result(
                initialization_success
            )
        )
    )

    return agent


def test_uav_initialization_calls_tool():

    agent = make_agent()

    agent.initialize_simulation(
        UAV_ACTION,
        make_startup_result()
    )

    agent.uav_simulation_tool.wait_for_initialization.assert_called_once_with()


def test_uav_initialization_success():

    agent = make_agent()

    result = agent.initialize_simulation(
        UAV_ACTION,
        make_startup_result()
    )

    assert result["success"] is True

    assert result["stage"] == "initialization"


def test_uav_initialization_failure():

    agent = make_agent(
        initialization_success=False
    )

    result = agent.initialize_simulation(
        UAV_ACTION,
        make_startup_result()
    )

    assert result["success"] is False

    assert result["stage"] == "initialization"


def test_uav_initialization_preserves_startup_evidence():

    agent = make_agent()

    startup = make_startup_result()

    result = agent.initialize_simulation(
        UAV_ACTION,
        startup
    )

    assert result["startup"] == startup

    assert result["startup"]["success"] is True


def test_uav_initialization_preserves_process_information():

    agent = make_agent()

    result = agent.initialize_simulation(
        UAV_ACTION,
        make_startup_result()
    )

    assert result["gazebo_pid"] == 1001

    assert result["px4_pid"] == 1002

    assert result["world_name"] == "security_lab"


def test_uav_initialization_preserves_initialization_evidence():

    agent = make_agent()

    result = agent.initialize_simulation(
        UAV_ACTION,
        make_startup_result()
    )

    assert result["initialization"] == (
        make_initialization_result()
    )


def test_uav_initialization_preserves_failure_message():

    agent = make_agent(
        initialization_success=False
    )

    result = agent.initialize_simulation(
        UAV_ACTION,
        make_startup_result()
    )

    assert result["message"] == (
        "Simulation terminated during initialization."
    )

    assert result["startup"]["success"] is True

    assert result["initialization"]["success"] is False


def test_uav_initialization_skips_failed_startup():

    agent = make_agent()

    startup = {
        "success": False,
        "stage": "startup",
        "message": "Startup failed."
    }

    result = agent.initialize_simulation(
        UAV_ACTION,
        startup
    )

    assert result == startup

    agent.uav_simulation_tool.wait_for_initialization.assert_not_called()


def test_uav_initialization_skips_other_tools():

    agent = make_agent()

    startup = make_startup_result()

    result = agent.initialize_simulation(
        GAZEBO_ACTION,
        startup
    )

    assert result == startup

    agent.uav_simulation_tool.wait_for_initialization.assert_not_called()


def test_mock_mode_skips_initialization():

    agent = AgentLoop(
        simulation_mode="mock"
    )

    startup = make_startup_result()

    result = agent.initialize_simulation(
        GAZEBO_ACTION,
        startup
    )

    assert result == startup


def test_real_mode_skips_initialization():

    agent = AgentLoop(
        simulation_mode="real"
    )

    startup = make_startup_result()

    result = agent.initialize_simulation(
        GAZEBO_ACTION,
        startup
    )

    assert result == startup


def test_initialization_does_not_modify_startup_result():

    agent = make_agent()

    startup = make_startup_result()

    agent.initialize_simulation(
        UAV_ACTION,
        startup
    )

    assert startup == make_startup_result()

    assert "initialization" not in startup


def test_initialization_does_not_mark_unverified_running():

    agent = make_agent()

    agent.initialize_simulation(
        UAV_ACTION,
        make_startup_result()
    )

    assert agent.simulation_state.running is False


def test_initialization_propagates_unexpected_error():

    agent = make_agent()

    agent.uav_simulation_tool.wait_for_initialization = (
        MagicMock(
            side_effect=RuntimeError(
                "Unexpected initialization error."
            )
        )
    )

    with pytest.raises(
        RuntimeError,
        match="Unexpected initialization error."
    ):

        agent.initialize_simulation(
            UAV_ACTION,
            make_startup_result()
        )
