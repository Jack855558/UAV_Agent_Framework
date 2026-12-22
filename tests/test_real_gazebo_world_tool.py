from unittest.mock import MagicMock

from simulation.gazebo.world_tool import (
    RealGazeboWorldTool
)

def create_mock_tool():

    builder = MagicMock()

    manager = MagicMock()

    verifier = MagicMock()

    manager.is_running.return_value = False

    tool = RealGazeboWorldTool(
        world_builder=builder,
        process_manager=manager,
        runtime_verifier=verifier
    )

    return tool, builder, manager, verifier

def test_real_gazebo_tool_name():

    tool, _, _, _ = create_mock_tool()

    assert tool.name == "create_gazebo_world"

def test_real_gazebo_tool_requires_world_name():

    tool, builder, manager, _ = create_mock_tool()

    result = tool.execute({})

    assert result["success"] is False

    builder.save_world.assert_not_called()

    manager.start.assert_not_called()

def test_real_gazebo_tool_launches_world():

    tool, builder, manager, _ = create_mock_tool()

    builder.save_world.return_value = (
        "simulation/worlds/research_lab.sdf"
    )

    manager.start.return_value = 1234

    result = tool.execute({
        "world_name": "research_lab"
    })

    assert result["success"] is True

    assert result["world_name"] == "research_lab"

    assert result["pid"] == 1234

    builder.save_world.assert_called_once_with(
        "research_lab"
    )

    manager.start.assert_called_once_with(
        "simulation/worlds/research_lab.sdf"
    )

def test_real_gazebo_tool_handles_builder_failure():

    tool, builder, manager, _ = create_mock_tool()

    builder.save_world.side_effect = ValueError(
        "Invalid world name."
    )

    result = tool.execute({
        "world_name": "../invalid_world"
    })

    assert result["success"] is False

    assert "Invalid world name" in result["message"]

    manager.start.assert_not_called()

def test_real_gazebo_tool_prevents_duplicate_launch():

    tool, builder, manager, _ = create_mock_tool()

    manager.is_running.return_value = True

    result = tool.execute({
        "world_name": "research_lab"
    })

    assert result["success"] is False

    builder.save_world.assert_not_called()

    manager.start.assert_not_called()

def test_real_gazebo_tool_verifies_world():

    tool, _, manager, verifier = create_mock_tool()

    manager.is_running.return_value = True

    verifier.wait_for_world.return_value = {
        "success": True,
        "expected": "research_lab",
        "actual": "research_lab",
        "message": "World verified."
    }

    result = tool.verify("research_lab")

    assert result["success"] is True

    assert result["actual"] == "research_lab"

    verifier.wait_for_world.assert_called_once_with(
        "research_lab"
    )

def test_real_gazebo_tool_rejects_stopped_simulator():

    tool, _, manager, verifier = create_mock_tool()

    manager.is_running.return_value = False

    result = tool.verify("research_lab")

    assert result["success"] is False

    verifier.wait_for_world.assert_not_called()

def test_real_gazebo_tool_stops_simulator():

    tool, _, manager, _ = create_mock_tool()

    tool.stop()

    manager.stop.assert_called_once()

    