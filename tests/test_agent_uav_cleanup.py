
import pytest

from unittest.mock import MagicMock

from agent.loop import AgentLoop


def test_uav_cleanup_calls_stop():

    agent = AgentLoop(
        simulation_mode="uav"
    )

    agent.uav_simulation_tool.stop = MagicMock()

    agent.cleanup_simulation()

    agent.uav_simulation_tool.stop.assert_called_once()


def test_uav_cleanup_marks_simulation_stopped():

    agent = AgentLoop(
        simulation_mode="uav"
    )

    agent.uav_simulation_tool.stop = MagicMock()

    agent.simulation_state.create_world(
        "security_lab"
    )

    agent.simulation_state.mark_running()

    agent.cleanup_simulation()

    assert agent.simulation_state.running is False


def test_uav_cleanup_preserves_world_name():

    agent = AgentLoop(
        simulation_mode="uav"
    )

    agent.uav_simulation_tool.stop = MagicMock()

    agent.simulation_state.create_world(
        "security_lab"
    )

    agent.simulation_state.mark_running()

    agent.cleanup_simulation()

    state = agent.simulation_state.get_state()

    assert state["world_name"] == "security_lab"


def test_uav_cleanup_can_be_called_repeatedly():

    agent = AgentLoop(
        simulation_mode="uav"
    )

    agent.uav_simulation_tool.stop = MagicMock()

    agent.cleanup_simulation()

    agent.cleanup_simulation()

    assert agent.uav_simulation_tool.stop.call_count == 2

    assert agent.simulation_state.running is False


def test_uav_cleanup_propagates_stop_failure():

    agent = AgentLoop(
        simulation_mode="uav"
    )

    agent.uav_simulation_tool.stop = MagicMock(
        side_effect=RuntimeError(
            "Simulation cleanup failed."
        )
    )

    with pytest.raises(
        RuntimeError,
        match="Simulation cleanup failed."
    ):

        agent.cleanup_simulation()


def test_uav_cleanup_does_not_mark_stopped_on_failure():

    agent = AgentLoop(
        simulation_mode="uav"
    )

    agent.simulation_state.create_world(
        "security_lab"
    )

    agent.simulation_state.mark_running()

    agent.uav_simulation_tool.stop = MagicMock(
        side_effect=RuntimeError(
            "Simulation cleanup failed."
        )
    )

    with pytest.raises(RuntimeError):

        agent.cleanup_simulation()

    assert agent.simulation_state.running is True


def test_real_cleanup_remains_supported():

    agent = AgentLoop(
        simulation_mode="real"
    )

    agent.real_gazebo_tool.stop = MagicMock()

    agent.simulation_state.create_world(
        "research_lab"
    )

    agent.simulation_state.mark_running()

    agent.cleanup_simulation()

    agent.real_gazebo_tool.stop.assert_called_once()

    assert agent.simulation_state.running is False


def test_mock_cleanup_remains_supported():

    agent = AgentLoop(
        simulation_mode="mock"
    )

    agent.cleanup_simulation()

    assert agent.uav_simulation_tool is None

    assert agent.real_gazebo_tool is None
