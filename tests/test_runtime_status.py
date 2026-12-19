from unittest.mock import MagicMock, patch

from agent.loop import AgentLoop

from simulation.gazebo.process_manager import (
    GazeboProcessManager
)

from simulation.gazebo.world_tool import (
    RealGazeboWorldTool
)

def test_manager_reports_inactive_status():

    manager = GazeboProcessManager()

    status = manager.get_status()

    assert status["status"] == "not_started"

    assert status["running"] is False

    assert status["pid"] is None

    assert status["exit_code"] is None

def test_manager_reports_running_status():

    manager = GazeboProcessManager()

    process = MagicMock()

    process.pid = 12345

    process.poll.return_value = None

    manager.process = process

    status = manager.get_status()

    assert status["status"] == "running"

    assert status["running"] is True

    assert status["pid"] == 12345

    assert status["exit_code"] is None

def test_manager_reports_exited_status():

    manager = GazeboProcessManager()

    process = MagicMock()

    process.pid = 12345

    process.poll.return_value = 1

    manager.process = process

    status = manager.get_status()

    assert status["status"] == "exited"

    assert status["running"] is False

    assert status["exit_code"] == 1

def test_real_tool_exposes_runtime_status():

    tool = RealGazeboWorldTool()

    expected_status = {
        "status": "running",
        "running": True,
        "pid": 12345,
        "exit_code": None
    }

    with patch.object(
        tool.process_manager,
        "get_status",
        return_value=expected_status
    ) as mock_status:

        result = tool.get_status()

    assert result == expected_status

    mock_status.assert_called_once()

def test_agent_detects_unexpected_termination():

    agent = AgentLoop(simulation_mode="real")

    agent.simulation_state.create_world(
        "research_lab"
    )

    agent.simulation_state.mark_running()

    with patch.object(
        agent.real_gazebo_tool,
        "get_status",
        return_value={
            "status": "exited",
            "running": False,
            "pid": 12345,
            "exit_code": 1
        }
    ):

        status = agent.refresh_simulation_status()

    assert status["unexpected_termination"] is True

    assert status["exit_code"] == 1

    assert agent.simulation_state.running is False

    assert (
        agent.simulation_state.world_name
        == "research_lab"
    )

def test_agent_preserves_healthy_simulation():

    agent = AgentLoop(simulation_mode="real")

    agent.simulation_state.create_world(
        "research_lab"
    )

    agent.simulation_state.mark_running()

    with patch.object(
        agent.real_gazebo_tool,
        "get_status",
        return_value={
            "status": "running",
            "running": True,
            "pid": 12345,
            "exit_code": None
        }
    ):

        status = agent.refresh_simulation_status()

    assert status["unexpected_termination"] is False

    assert agent.simulation_state.running is True

def test_agent_reports_mock_runtime_status():

    agent = AgentLoop(simulation_mode="mock")

    status = agent.refresh_simulation_status()

    assert status["status"] == "mock"

    assert status["running"] is False

    assert status["unexpected_termination"] is False

def test_agent_distinguishes_normal_cleanup():

    agent = AgentLoop(simulation_mode="real")

    agent.simulation_state.create_world(
        "research_lab"
    )

    agent.simulation_state.mark_running()

    agent.cleanup_simulation()

    status = agent.refresh_simulation_status()

    assert status["running"] is False

    assert status["unexpected_termination"] is False

def test_agent_does_not_trust_unverified_process():

    agent = AgentLoop(simulation_mode="real")

    with patch.object(
        agent.real_gazebo_tool,
        "get_status",
        return_value={
            "status": "running",
            "running": True,
            "pid": 12345,
            "exit_code": None
        }
    ):

        status = agent.refresh_simulation_status()

    assert status["running"] is True

    assert agent.simulation_state.running is False

    assert agent.simulation_state.world_name is None
    