import pytest

from unittest.mock import patch

from agent.loop import AgentLoop
from agent.tools import GazeboWorldTool

from simulation.gazebo.world_tool import (
    RealGazeboWorldTool
)

def test_agent_defaults_to_mock_mode():

    agent = AgentLoop()

    assert agent.simulation_mode == "mock"

    assert agent.real_gazebo_tool is None

    assert isinstance(
        agent.tool_registry.tools["create_gazebo_world"],
        GazeboWorldTool
    )

def test_agent_registers_real_gazebo_tool():

    agent = AgentLoop(simulation_mode="real")

    assert agent.simulation_mode == "real"

    assert isinstance(
        agent.real_gazebo_tool,
        RealGazeboWorldTool
    )

    assert (
        agent.tool_registry.tools["create_gazebo_world"]
        is agent.real_gazebo_tool
    )

def test_agent_rejects_invalid_simulation_mode():

    with pytest.raises(ValueError):

        AgentLoop(simulation_mode="invalid")

def test_agent_uses_real_runtime_verification():

    agent = AgentLoop(simulation_mode="real")

    expected_result = {
        "success": True,
        "expected": "research_lab",
        "actual": "research_lab",
        "message": "Gazebo world verified."
    }

    with patch.object(
        agent.real_gazebo_tool,
        "verify",
        return_value=expected_result
    ) as mock_verify:

        result = agent.verify_world("research_lab")

    assert result["success"] is True

    assert agent.last_verification == expected_result

    mock_verify.assert_called_once_with(
        "research_lab"
    )

def test_agent_cleans_up_real_simulation():

    agent = AgentLoop(simulation_mode="real")

    with patch.object(
        agent.real_gazebo_tool,
        "stop"
    ) as mock_stop:

        agent.cleanup_simulation()

    mock_stop.assert_called_once()

def test_agent_cleans_up_failed_execution():

    agent = AgentLoop(
        simulation_mode="real",
        max_iterations=1
    )

    with (
        patch.object(
            agent.real_gazebo_tool,
            "execute",
            return_value={
                "success": False,
                "message": "Gazebo launch failed."
            }
        ),
        patch.object(
            agent.real_gazebo_tool,
            "verify",
            return_value={
                "success": False,
                "expected": "test_world",
                "actual": None,
                "message": "World not found."
            }
        )as mock_verify,
        patch.object(
            agent.real_gazebo_tool,
            "stop"
        ) as mock_stop
    ):
        
        result = agent.run("Create a Gazebo world.")

    assert result["success"] is False

    assert mock_stop.call_count == 2

    mock_verify.assert_not_called()

def test_agent_preserves_successful_simulation():

    agent = AgentLoop(simulation_mode="real")

    with (
        patch.object(
            agent.real_gazebo_tool,
            "execute",
            return_value={
                "success": True,
                "message": "Gazebo launched."
            }
        ),
        patch.object(
            agent.real_gazebo_tool,
            "verify",
            return_value={
                "success": True,
                "expected": "test_world",
                "actual": "test_world",
                "message": "World verified."
            }
        ),
        patch.object(
            agent.real_gazebo_tool,
            "stop"
        ) as mock_stop
    ):

        result = agent.run("Create a Gazebo world.")

    assert result["success"] is True

    assert mock_stop.call_count == 1