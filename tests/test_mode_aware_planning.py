
from unittest.mock import patch

from agent.loop import AgentLoop


def test_mock_mode_planning_tool_name():

    agent = AgentLoop(simulation_mode="mock")

    assert agent.get_planning_tool_name() == (
        "create_gazebo_world"
    )


def test_real_mode_planning_tool_name():

    agent = AgentLoop(simulation_mode="real")

    assert agent.get_planning_tool_name() == (
        "create_gazebo_world"
    )


def test_uav_mode_planning_tool_name():

    agent = AgentLoop(simulation_mode="uav")

    assert agent.get_planning_tool_name() == (
        "create_uav_simulation"
    )


def test_mock_mode_default_plan():

    agent = AgentLoop(simulation_mode="mock")

    plan = agent.plan("Create a Gazebo world.")

    assert plan["actions"][0]["tool"] == (
        "create_gazebo_world"
    )


def test_real_mode_default_plan():

    agent = AgentLoop(simulation_mode="real")

    plan = agent.plan("Create a Gazebo world.")

    assert plan["actions"][0]["tool"] == (
        "create_gazebo_world"
    )


def test_uav_mode_default_plan():

    agent = AgentLoop(simulation_mode="uav")

    plan = agent.plan("Create a UAV simulation.")

    assert plan["actions"][0]["tool"] == (
        "create_uav_simulation"
    )


def test_uav_default_plan_preserves_task():

    agent = AgentLoop(simulation_mode="uav")

    task = "Create a UAV simulation."

    plan = agent.plan(task)

    assert plan["task"] == task


def test_uav_default_plan_has_pending_status():

    agent = AgentLoop(simulation_mode="uav")

    plan = agent.plan("Create a UAV simulation.")

    assert plan["status"] == "pending"


def test_uav_default_plan_contains_one_action():

    agent = AgentLoop(simulation_mode="uav")

    plan = agent.plan("Create a UAV simulation.")

    assert len(plan["actions"]) == 1


def test_uav_default_plan_contains_valid_inputs():

    agent = AgentLoop(simulation_mode="uav")

    plan = agent.plan("Create a UAV simulation.")

    assert plan["actions"][0]["inputs"] == {
        "world_name": "test_world"
    }


def test_uav_default_plan_passes_validation():

    agent = AgentLoop(simulation_mode="uav")

    plan = agent.plan("Create a UAV simulation.")

    agent.plan_validator.validate(
        plan,
        agent.tool_registry.tools.keys()
    )


def test_uav_planning_does_not_launch_simulation():

    with patch(
        "simulation.coordinator.SimulationCoordinator.start"
    ) as mock_start:

        agent = AgentLoop(simulation_mode="uav")

        agent.plan("Create a UAV simulation.")

        mock_start.assert_not_called()

        assert not agent.uav_simulation_tool.is_running()
