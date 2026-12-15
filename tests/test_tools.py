
from agent.tools import GazeboWorldTool
from simulation.state import SimulationState


def test_gazebo_tool_success():

    tool = GazeboWorldTool()

    result = tool.execute({
        "world_name": "swarm_test"
    })

    assert result["success"] is True
    assert "swarm_test" in result["message"]


def test_gazebo_tool_missing_world_name():

    tool = GazeboWorldTool()

    result = tool.execute({})

    assert result["success"] is False

def test_gazebo_tool_updates_simulation_state():

    state = SimulationState()
    tool = GazeboWorldTool(state)

    result = tool.execute({
        "world_name": "test_world"
    })

    assert result["success"] is True
    assert state.get_state()["world_name"] == "test_world"

def test_failed_tool_does_not_modify_state():

    state = SimulationState()
    tool = GazeboWorldTool(state)

    result = tool.execute({})

    assert result["success"] is False
    assert state.get_state()["world_name"] is None