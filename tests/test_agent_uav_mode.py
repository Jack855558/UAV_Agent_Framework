
import pytest

from unittest.mock import patch

from agent.loop import AgentLoop
from agent.tools import ToolRegistry, GazeboWorldTool
from simulation.gazebo.world_tool import RealGazeboWorldTool
from simulation.uav_simulation_tool import UAVSimulationTool


def test_agent_accepts_uav_simulation_mode():

    agent = AgentLoop(simulation_mode="uav")

    assert agent.simulation_mode == "uav"


def test_agent_default_simulation_mode_remains_mock():

    agent = AgentLoop()

    assert agent.simulation_mode == "mock"


def test_agent_accepts_all_supported_simulation_modes():

    for mode in ["mock", "real", "uav"]:

        agent = AgentLoop(simulation_mode=mode)

        assert agent.simulation_mode == mode


def test_agent_rejects_unsupported_simulation_mode():

    with pytest.raises(ValueError):

        AgentLoop(simulation_mode="unsupported")


def test_agent_registers_uav_simulation_tool():

    agent = AgentLoop(simulation_mode="uav")

    assert "create_uav_simulation" in agent.tool_registry.tools

    tool = agent.tool_registry.tools["create_uav_simulation"]

    assert isinstance(tool, UAVSimulationTool)

    assert tool is agent.uav_simulation_tool


def test_agent_uav_mode_does_not_register_gazebo_world_tool():

    agent = AgentLoop(simulation_mode="uav")

    assert "create_gazebo_world" not in agent.tool_registry.tools

    assert agent.real_gazebo_tool is None


def test_agent_preserves_mock_tool_registration():

    agent = AgentLoop(simulation_mode="mock")

    tool = agent.tool_registry.tools["create_gazebo_world"]

    assert isinstance(tool, GazeboWorldTool)

    assert agent.uav_simulation_tool is None


def test_agent_preserves_real_tool_registration():

    agent = AgentLoop(simulation_mode="real")

    tool = agent.tool_registry.tools["create_gazebo_world"]

    assert isinstance(tool, RealGazeboWorldTool)

    assert tool is agent.real_gazebo_tool

    assert agent.uav_simulation_tool is None


def test_agent_uav_mode_rejects_custom_registry():

    registry = ToolRegistry()

    with pytest.raises(ValueError):

        AgentLoop(
            simulation_mode="uav",
            tool_registry=registry
        )


def test_agent_uav_mode_does_not_launch_simulation():

    with patch(
        "simulation.coordinator.SimulationCoordinator.start"
    ) as mock_start:

        agent = AgentLoop(simulation_mode="uav")

        mock_start.assert_not_called()

        assert not agent.uav_simulation_tool.is_running()
