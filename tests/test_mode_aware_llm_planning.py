
import json
import pytest

from unittest.mock import MagicMock, patch

from agent.loop import AgentLoop


def make_uav_agent(inputs=None):

    if inputs is None:

        inputs = {
            "world_name": "research_lab"
        }

    adapter = MagicMock()

    adapter.generate.return_value = json.dumps({
        "actions": [
            {
                "tool": "create_uav_simulation",
                "inputs": inputs
            }
        ]
    })

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_plan_repairs=0
    )

    return agent, adapter


def test_mock_mode_prompt_uses_gazebo_tool():

    agent = AgentLoop(simulation_mode="mock")

    prompt = agent.build_planning_system_prompt()

    assert "create_gazebo_world" in prompt
    assert "create_uav_simulation" not in prompt


def test_real_mode_prompt_uses_gazebo_tool():

    agent = AgentLoop(simulation_mode="real")

    prompt = agent.build_planning_system_prompt()

    assert "create_gazebo_world" in prompt
    assert "create_uav_simulation" not in prompt


def test_uav_mode_prompt_uses_uav_tool():

    agent = AgentLoop(simulation_mode="uav")

    prompt = agent.build_planning_system_prompt()

    assert "create_uav_simulation" in prompt
    assert "create_gazebo_world" not in prompt


def test_uav_prompt_describes_simulators():

    agent = AgentLoop(simulation_mode="uav")

    prompt = agent.build_planning_system_prompt()

    assert "Gazebo" in prompt
    assert "PX4" in prompt
    assert "X500" in prompt


def test_uav_prompt_describes_supported_inputs():

    agent = AgentLoop(simulation_mode="uav")

    prompt = agent.build_planning_system_prompt()

    assert "world_name" in prompt
    assert "headless" in prompt
    assert "readiness_timeout" in prompt


def test_uav_prompt_requires_json():

    agent = AgentLoop(simulation_mode="uav")

    prompt = agent.build_planning_system_prompt()

    assert "Return only valid JSON" in prompt


def test_uav_prompt_requires_single_action():

    agent = AgentLoop(simulation_mode="uav")

    prompt = agent.build_planning_system_prompt()

    assert "Generate exactly one action" in prompt


def test_uav_prompt_describes_graphical_mode():

    agent = AgentLoop(simulation_mode="uav")

    prompt = agent.build_planning_system_prompt()

    assert "graphical interface" in prompt
    assert "headless to false" in prompt


def test_llm_generates_uav_plan():

    agent, adapter = make_uav_agent()

    plan = agent.plan(
        "Create a UAV simulation called research_lab."
    )

    assert plan["actions"][0]["tool"] == (
        "create_uav_simulation"
    )


def test_llm_uav_plan_preserves_world_name():

    agent, adapter = make_uav_agent()

    plan = agent.plan(
        "Create a UAV simulation called research_lab."
    )

    assert plan["actions"][0]["inputs"]["world_name"] == (
        "research_lab"
    )


def test_llm_uav_plan_preserves_optional_inputs():

    agent, adapter = make_uav_agent({
        "world_name": "research_lab",
        "headless": False,
        "readiness_timeout": 60
    })

    plan = agent.plan(
        "Create research_lab with a graphical interface "
        "and a readiness timeout of 60 seconds."
    )

    assert plan["actions"][0]["inputs"] == {
        "world_name": "research_lab",
        "headless": False,
        "readiness_timeout": 60
    }


def test_llm_receives_uav_system_prompt():

    agent, adapter = make_uav_agent()

    agent.plan("Create a UAV simulation.")

    messages = adapter.generate.call_args.args[0]

    assert messages[0]["role"] == "system"

    assert "create_uav_simulation" in (
        messages[0]["content"]
    )


def test_llm_receives_original_user_request():

    agent, adapter = make_uav_agent()

    task = "Create a simulation called research_lab."

    agent.plan(task)

    messages = adapter.generate.call_args.args[0]

    assert messages[1] == {
        "role": "user",
        "content": task
    }


def test_uav_llm_plan_rejects_invalid_inputs():

    agent, adapter = make_uav_agent({
        "world_name": "../invalid_world"
    })

    with pytest.raises(ValueError):

        agent.plan("Create a UAV simulation.")


def test_uav_llm_plan_rejects_wrong_tool():

    agent, adapter = make_uav_agent()

    adapter.generate.return_value = json.dumps({
        "actions": [
            {
                "tool": "create_gazebo_world",
                "inputs": {
                    "world_name": "research_lab"
                }
            }
        ]
    })

    with pytest.raises(ValueError):

        agent.plan("Create a UAV simulation.")


def test_uav_llm_planning_does_not_launch_simulation():

    with patch(
        "simulation.coordinator.SimulationCoordinator.start"
    ) as mock_start:

        agent, adapter = make_uav_agent()

        agent.plan("Create a UAV simulation.")

        mock_start.assert_not_called()

        assert not agent.uav_simulation_tool.is_running()
