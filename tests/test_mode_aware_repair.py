
import json
import pytest

from unittest.mock import MagicMock, patch

from agent.loop import AgentLoop

from agent.repair import (
    build_tool_instructions,
    RepairPromptBuilder,
    ExecutionRepairPromptBuilder
)


def make_uav_response(
    world_name="security_lab",
    headless=True
):

    return json.dumps({
        "actions": [
            {
                "tool": "create_uav_simulation",
                "inputs": {
                    "world_name": world_name,
                    "headless": headless
                }
            }
        ]
    })


def make_planning_messages(
    tool_name="create_uav_simulation"
):

    builder = RepairPromptBuilder()

    return builder.build(
        task="Create security_lab.",
        previous_response="Invalid response",
        error="Invalid JSON response.",
        tool_name=tool_name
    )


def make_execution_messages(
    tool_name="create_uav_simulation"
):

    builder = ExecutionRepairPromptBuilder()

    return builder.build(
        task="Create security_lab.",
        previous_action={
            "tool": tool_name,
            "inputs": {
                "world_name": "security_lab"
            }
        },
        observation={
            "success": False,
            "message": "Startup failed."
        },
        verification={
            "success": False,
            "message": "Simulation not running."
        },
        simulation_state={
            "running": False
        },
        tool_name=tool_name
    )


def test_default_tool_instructions():

    instructions = build_tool_instructions()

    assert "create_gazebo_world" in instructions
    assert "create_uav_simulation" not in instructions


def test_uav_tool_instructions():

    instructions = build_tool_instructions(
        "create_uav_simulation"
    )

    assert "create_uav_simulation" in instructions
    assert "create_gazebo_world" not in instructions


def test_uav_tool_instructions_describe_inputs():

    instructions = build_tool_instructions(
        "create_uav_simulation"
    )

    assert "world_name" in instructions
    assert "headless" in instructions
    assert "readiness_timeout" in instructions


def test_uav_tool_instructions_describe_simulators():

    instructions = build_tool_instructions(
        "create_uav_simulation"
    )

    assert "Gazebo" in instructions
    assert "PX4" in instructions
    assert "X500" in instructions


def test_repair_instructions_reject_unknown_tool():

    with pytest.raises(ValueError):

        build_tool_instructions("unknown_tool")


def test_planning_repair_uses_uav_tool():

    messages = make_planning_messages()

    assert "create_uav_simulation" in (
        messages[0]["content"]
    )

    assert "create_gazebo_world" not in (
        messages[0]["content"]
    )


def test_planning_repair_preserves_failure_evidence():

    messages = make_planning_messages()

    content = messages[1]["content"]

    assert "Create security_lab." in content
    assert "Invalid response" in content
    assert "Invalid JSON response." in content


def test_planning_repair_default_remains_gazebo():

    builder = RepairPromptBuilder()

    messages = builder.build(
        task="Create a world.",
        previous_response="Invalid response",
        error="Invalid JSON."
    )

    assert "create_gazebo_world" in (
        messages[0]["content"]
    )


def test_execution_repair_uses_uav_tool():

    messages = make_execution_messages()

    assert "create_uav_simulation" in (
        messages[0]["content"]
    )

    assert "create_gazebo_world" not in (
        messages[0]["content"]
    )


def test_execution_repair_preserves_failure_evidence():

    messages = make_execution_messages()

    content = messages[1]["content"]

    assert "Startup failed." in content
    assert "Simulation not running." in content
    assert "security_lab" in content
    assert '"running": false' in content


def test_execution_repair_cannot_claim_success():

    messages = make_execution_messages()

    assert "Do not claim that execution succeeded." in (
        messages[0]["content"]
    )


def test_execution_repair_default_remains_gazebo():

    builder = ExecutionRepairPromptBuilder()

    messages = builder.build(
        task="Create a world.",
        previous_action={},
        observation={},
        verification={},
        simulation_state={}
    )

    assert "create_gazebo_world" in (
        messages[0]["content"]
    )


def test_agent_repairs_invalid_uav_json():

    adapter = MagicMock()

    adapter.generate.side_effect = [
        "Invalid JSON",
        make_uav_response()
    ]

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_plan_repairs=1
    )

    plan = agent.plan("Create security_lab.")

    assert adapter.generate.call_count == 2

    assert plan["actions"][0]["tool"] == (
        "create_uav_simulation"
    )


def test_agent_repairs_invalid_uav_inputs():

    adapter = MagicMock()

    adapter.generate.side_effect = [
        make_uav_response(headless="true"),
        make_uav_response(headless=True)
    ]

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_plan_repairs=1
    )

    plan = agent.plan("Create security_lab.")

    assert plan["actions"][0]["inputs"]["headless"] is True

    repair_messages = (
        adapter.generate.call_args_list[1].args[0]
    )

    assert "Headless must be a boolean." in (
        repair_messages[1]["content"]
    )

    assert "create_uav_simulation" in (
        repair_messages[0]["content"]
    )


def test_agent_repairs_wrong_uav_tool():

    adapter = MagicMock()

    wrong_response = json.dumps({
        "actions": [
            {
                "tool": "create_gazebo_world",
                "inputs": {
                    "world_name": "security_lab"
                }
            }
        ]
    })

    adapter.generate.side_effect = [
        wrong_response,
        make_uav_response()
    ]

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_plan_repairs=1
    )

    plan = agent.plan("Create security_lab.")

    assert plan["actions"][0]["tool"] == (
        "create_uav_simulation"
    )

    repair_messages = (
        adapter.generate.call_args_list[1].args[0]
    )

    assert "Unknown tool." in (
        repair_messages[1]["content"]
    )


def test_agent_respects_uav_planning_repair_limit():

    adapter = MagicMock()

    adapter.generate.return_value = "Invalid JSON"

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_plan_repairs=2
    )

    with pytest.raises(ValueError):

        agent.plan("Create security_lab.")

    assert adapter.generate.call_count == 3


def test_agent_execution_repair_uses_uav_tool():

    adapter = MagicMock()

    adapter.generate.return_value = make_uav_response()

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter
    )

    agent.last_observation = {
        "success": False,
        "message": "Startup failed."
    }

    agent.last_verification = {
        "success": False,
        "message": "Simulation not running."
    }

    previous_action = {
        "tool": "create_uav_simulation",
        "inputs": {
            "world_name": "security_lab"
        }
    }

    actions = agent.replan_execution(
        task="Create security_lab.",
        previous_action=previous_action
    )

    messages = adapter.generate.call_args.args[0]

    assert "create_uav_simulation" in (
        messages[0]["content"]
    )

    assert "Startup failed." in (
        messages[1]["content"]
    )

    assert actions[0]["tool"] == (
        "create_uav_simulation"
    )


def test_uav_planning_repair_does_not_launch_simulation():

    adapter = MagicMock()

    adapter.generate.side_effect = [
        "Invalid JSON",
        make_uav_response()
    ]

    with patch(
        "simulation.coordinator.SimulationCoordinator.start"
    ) as mock_start:

        agent = AgentLoop(
            simulation_mode="uav",
            llm_adapter=adapter,
            max_plan_repairs=1
        )

        agent.plan("Create security_lab.")

        mock_start.assert_not_called()

        assert not agent.uav_simulation_tool.is_running()
