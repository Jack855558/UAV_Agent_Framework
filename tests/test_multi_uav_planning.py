
import json
import pytest

from unittest.mock import MagicMock

from agent.planner import PlanValidator
from agent.repair import (
    build_tool_instructions,
    RepairPromptBuilder,
    ExecutionRepairPromptBuilder
)
from agent.loop import AgentLoop


def make_plan(**inputs):

    return {
        "actions": [
            {
                "tool": "create_uav_simulation",
                "inputs": {
                    "world_name": "swarm_lab",
                    **inputs
                }
            }
        ]
    }


def validate(plan):

    return PlanValidator().validate(
        plan,
        ["create_uav_simulation"]
    )


def test_legacy_single_uav_plan_remains_valid():

    assert validate(make_plan())


@pytest.mark.parametrize("count", [1, 2, 3])
def test_valid_vehicle_counts(count):

    assert validate(
        make_plan(vehicle_count=count)
    )


@pytest.mark.parametrize(
    "count",
    [0, -1, 4, True, False, 2.5, "3", None]
)
def test_invalid_vehicle_counts(count):

    with pytest.raises(
        ValueError,
        match="Vehicle count"
    ):

        validate(
            make_plan(vehicle_count=count)
        )


@pytest.mark.parametrize(
    "spacing",
    [1, 3, 3.048, 10, 20]
)
def test_valid_spacing(spacing):

    assert validate(
        make_plan(spacing_m=spacing)
    )


@pytest.mark.parametrize(
    "spacing",
    [
        0,
        -1,
        0.5,
        21,
        True,
        "3",
        None,
        float("nan"),
        float("inf")
    ]
)
def test_invalid_spacing(spacing):

    with pytest.raises(
        ValueError,
        match="Spacing"
    ):

        validate(
            make_plan(spacing_m=spacing)
        )


def test_complete_multi_uav_plan():

    plan = make_plan(
        vehicle_count=3,
        spacing_m=3.048,
        headless=False,
        readiness_timeout=60
    )

    assert validate(plan)


def test_validator_does_not_modify_plan():

    plan = make_plan()

    original = json.dumps(plan)

    validate(plan)

    assert json.dumps(plan) == original


def test_unsupported_spacing_unit_rejected():

    with pytest.raises(
        ValueError,
        match="Unsupported"
    ):

        validate(
            make_plan(spacing_feet=10)
        )


def test_shared_instructions_support_multiple_uavs():

    instructions = build_tool_instructions(
        "create_uav_simulation"
    )

    assert "vehicle_count" in instructions
    assert "spacing_m" in instructions
    assert "3.048" in instructions
    assert "exactly one X500 UAV" not in instructions


def test_planning_prompt_supports_multiple_uavs():

    agent = AgentLoop(
        simulation_mode="uav"
    )

    prompt = agent.build_planning_system_prompt()

    assert "vehicle_count" in prompt
    assert "spacing_m" in prompt
    assert "3.048" in prompt


def test_plan_repair_supports_multiple_uavs():

    messages = RepairPromptBuilder().build(
        task="Create three UAVs ten feet apart.",
        previous_response="Invalid response",
        error="Invalid JSON response.",
        tool_name="create_uav_simulation"
    )

    system_prompt = messages[0]["content"]

    assert "vehicle_count" in system_prompt
    assert "spacing_m" in system_prompt
    assert "3.048" in system_prompt


def test_execution_repair_supports_multiple_uavs():

    messages = ExecutionRepairPromptBuilder().build(
        task="Create three UAVs ten feet apart.",
        previous_action=make_plan(
            vehicle_count=3,
            spacing_m=3.048
        )["actions"][0],
        observation={"success": False},
        verification={"success": False},
        simulation_state={},
        tool_name="create_uav_simulation"
    )

    system_prompt = messages[0]["content"]

    assert "vehicle_count" in system_prompt
    assert "spacing_m" in system_prompt
    assert "3.048" in system_prompt


def test_agent_accepts_multi_uav_llm_plan():

    adapter = MagicMock()

    adapter.generate.return_value = json.dumps(
        make_plan(
            vehicle_count=3,
            spacing_m=3.048,
            headless=False
        )
    )

    agent = AgentLoop(
        llm_adapter=adapter,
        simulation_mode="uav"
    )

    plan = agent.plan(
        "Create three UAVs ten feet apart "
        "in swarm_lab with a graphical interface."
    )

    inputs = plan["actions"][0]["inputs"]

    assert inputs["vehicle_count"] == 3
    assert inputs["spacing_m"] == 3.048
    assert inputs["headless"] is False


def test_agent_rejects_invalid_swarm_plan():

    adapter = MagicMock()

    adapter.generate.return_value = json.dumps(
        make_plan(vehicle_count=4)
    )

    agent = AgentLoop(
        llm_adapter=adapter,
        simulation_mode="uav",
        max_plan_repairs=0
    )

    with pytest.raises(
        ValueError,
        match="Requested vehicle count"
    ):

        agent.plan("Create four UAVs.")

    adapter.generate.assert_not_called()


def test_agent_repairs_invalid_swarm_plan():

    adapter = MagicMock()

    adapter.generate.side_effect = [
        json.dumps(
            make_plan(vehicle_count="3")
        ),
        json.dumps(
            make_plan(
                vehicle_count=3,
                spacing_m=3.048
            )
        )
    ]

    agent = AgentLoop(
        llm_adapter=adapter,
        simulation_mode="uav",
        max_plan_repairs=1
    )

    plan = agent.plan(
        "Create three UAVs ten feet apart."
    )

    inputs = plan["actions"][0]["inputs"]

    assert inputs["vehicle_count"] == 3
    assert inputs["spacing_m"] == 3.048

    assert adapter.generate.call_count == 2
    assert len(agent.planning_history) == 2

    assert not agent.planning_history[0]["success"]
    assert agent.planning_history[1]["success"]
