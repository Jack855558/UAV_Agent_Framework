import pytest

from unittest.mock import patch

from simulation.state import SimulationState

from agent.loop import AgentLoop

def test_simulation_state_marks_running():

    state = SimulationState()

    state.create_world("research_lab")

    state.mark_running()

    assert state.running is True

    assert state.world_name == "research_lab"

def test_simulation_state_requires_world_to_run():

    state = SimulationState()

    with pytest.raises(ValueError):

        state.mark_running()

    assert state.running is False
def test_simulation_state_marks_stopped():

    state = SimulationState()

    state.create_world("research_lab")

    state.mark_running()

    state.mark_stopped()

    assert state.running is False

    assert state.world_name == "research_lab"

def test_agent_synchronizes_verified_world():

    agent = AgentLoop(simulation_mode="real")

    with patch.object(
        agent.real_gazebo_tool,
        "verify",
        return_value={
            "success": True,
            "expected": "research_lab",
            "actual": "research_lab",
            "message": "World verified."
        }
    ):

        agent.verify_world("research_lab")

    state = agent.simulation_state.get_state()

    assert state["world_name"] == "research_lab"

    assert state["running"] is True

def test_agent_clears_unverified_state():

    agent = AgentLoop(simulation_mode="real")

    agent.simulation_state.create_world(
        "research_lab"
    )

    agent.simulation_state.mark_running()

    with patch.object(
        agent.real_gazebo_tool,
        "verify",
        return_value={
            "success": False,
            "expected": "research_lab",
            "actual": None,
            "message": "World not found."
        }
    ):

        agent.verify_world("research_lab")

    state = agent.simulation_state.get_state()

    assert state["world_name"] is None

    assert state["running"] is False

def test_agent_synchronizes_cleanup():

    agent = AgentLoop(simulation_mode="real")

    agent.simulation_state.create_world(
        "research_lab"
    )

    agent.simulation_state.mark_running()

    with patch.object(
        agent.real_gazebo_tool,
        "stop"
    ) as mock_stop:

        agent.cleanup_simulation()

    state = agent.simulation_state.get_state()

    assert state["running"] is False

    assert state["world_name"] == "research_lab"

    mock_stop.assert_called_once()

def test_mock_state_behavior_is_preserved():

    agent = AgentLoop(simulation_mode="mock")

    result = agent.run(
        "Create a Gazebo world."
    )

    state = agent.simulation_state.get_state()

    assert result["success"] is True

    assert state["world_name"] == "test_world"

    assert state["running"] is False
