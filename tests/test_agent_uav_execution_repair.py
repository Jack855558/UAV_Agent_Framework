
import json

from unittest.mock import MagicMock

import pytest

from agent.loop import AgentLoop


TASK = "Create a headless UAV simulation called repair_lab."


def make_plan(timeout=30):

    return json.dumps({
        "actions": [
            {
                "tool": "create_uav_simulation",
                "inputs": {
                    "world_name": "repair_lab",
                    "headless": True,
                    "readiness_timeout": timeout
                }
            }
        ]
    })


def make_startup(success=True):

    return {
        "success": success,
        "stage": "startup",
        "world_name": "repair_lab",
        "message": (
            "Simulation started."
            if success
            else "Simulation readiness timeout exceeded."
        )
    }


def make_initialization(success=True):

    return {
        "success": success,
        "stage": "initialization",
        "elapsed_seconds": 20.0 if success else 5.0,
        "message": (
            "Initialization completed."
            if success
            else "Simulation terminated during initialization."
        )
    }


def make_verification(success=True):

    return {
        "success": success,
        "stage": "verification",
        "checks": {
            "world": {
                "success": True,
                "actual": "repair_lab"
            },
            "vehicle_count": {
                "success": True,
                "actual": 1,
                "vehicles": ["x500_0"]
            },
            "px4_sensors": {
                "success": success
            }
        },
        "failed_checks": (
            [] if success else ["px4_sensors"]
        ),
        "message": (
            "Simulation verification passed."
            if success
            else "Simulation verification failed."
        )
    }


def make_agent(
    max_iterations=2,
    enable_execution_repair=True
):

    adapter = MagicMock()

    adapter.generate.side_effect = [
        make_plan(timeout=5),
        make_plan(timeout=60)
    ]

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_iterations=max_iterations,
        enable_execution_repair=enable_execution_repair
    )

    tool = agent.uav_simulation_tool

    tool.execute = MagicMock(
        return_value=make_startup()
    )

    tool.wait_for_initialization = MagicMock(
        return_value=make_initialization()
    )

    tool.verify = MagicMock(
        return_value=make_verification()
    )

    tool.stop = MagicMock()

    return agent


def test_successful_execution_requires_no_repair():

    agent = make_agent()

    result = agent.run(TASK)

    assert result["success"] is True

    assert result["iterations"] == 1

    assert agent.llm_adapter.generate.call_count == 1


def test_agent_recovers_from_startup_failure():

    agent = make_agent()

    agent.uav_simulation_tool.execute.side_effect = [
        make_startup(False),
        make_startup(True)
    ]

    result = agent.run(TASK)

    assert result["success"] is True

    assert result["iterations"] == 2


def test_agent_recovers_from_initialization_failure():

    agent = make_agent()

    agent.uav_simulation_tool.wait_for_initialization.side_effect = [
        make_initialization(False),
        make_initialization(True)
    ]

    result = agent.run(TASK)

    assert result["success"] is True

    assert result["iterations"] == 2


def test_agent_recovers_from_verification_failure():

    agent = make_agent()

    agent.uav_simulation_tool.verify.side_effect = [
        make_verification(False),
        make_verification(True)
    ]

    result = agent.run(TASK)

    assert result["success"] is True

    assert result["iterations"] == 2


def test_agent_executes_revised_configuration():

    agent = make_agent()

    agent.uav_simulation_tool.execute.side_effect = [
        make_startup(False),
        make_startup(True)
    ]

    agent.run(TASK)

    calls = agent.uav_simulation_tool.execute.call_args_list

    assert calls[0].args[0]["readiness_timeout"] == 5

    assert calls[1].args[0]["readiness_timeout"] == 60


def test_agent_preserves_original_failure_evidence():

    agent = make_agent()

    agent.uav_simulation_tool.verify.side_effect = [
        make_verification(False),
        make_verification(True)
    ]

    result = agent.run(TASK)

    first_attempt = result["history"][0]

    second_attempt = result["history"][1]

    assert first_attempt["verification"]["success"] is False

    assert first_attempt["verification"]["failed_checks"] == [
        "px4_sensors"
    ]

    assert second_attempt["verification"]["success"] is True


def test_agent_records_repair_decisions():

    agent = make_agent()

    agent.uav_simulation_tool.execute.side_effect = [
        make_startup(False),
        make_startup(True)
    ]

    result = agent.run(TASK)

    assert result["history"][0]["repair"]["status"] == "retry"

    assert result["history"][1]["repair"]["status"] == "success"


def test_agent_provides_failure_evidence_to_llm():

    agent = make_agent()

    agent.uav_simulation_tool.execute.side_effect = [
        make_startup(False),
        make_startup(True)
    ]

    agent.run(TASK)

    repair_messages = (
        agent.llm_adapter.generate.call_args_list[1].args[0]
    )

    user_message = repair_messages[1]["content"]

    assert TASK in user_message

    assert "Previous action:" in user_message

    assert "Tool observation:" in user_message

    assert "Verification result:" in user_message

    assert "Simulation readiness timeout exceeded." in user_message


def test_agent_cleans_up_before_retry():

    agent = make_agent()

    tool = agent.uav_simulation_tool

    events = []

    def execute(inputs):

        events.append("execute")

        return make_startup(
            events.count("execute") > 1
        )

    def stop():

        events.append("stop")

    tool.execute.side_effect = execute

    tool.stop.side_effect = stop

    result = agent.run(TASK)

    assert result["success"] is True

    assert events == [
        "stop",
        "execute",
        "stop",
        "execute"
    ]


def test_agent_stops_at_iteration_limit():

    agent = make_agent(max_iterations=2)

    agent.uav_simulation_tool.execute.return_value = (
        make_startup(False)
    )

    result = agent.run(TASK)

    assert result["success"] is False

    assert result["iterations"] == 2

    assert result["history"][-1]["repair"]["status"] == "failed"

    assert agent.uav_simulation_tool.execute.call_count == 2

    assert agent.llm_adapter.generate.call_count == 2


def test_agent_rejects_invalid_execution_repair():

    agent = make_agent()

    agent.llm_adapter.generate.side_effect = [
        make_plan(),
        "This is not valid JSON."
    ]

    agent.uav_simulation_tool.execute.return_value = (
        make_startup(False)
    )

    result = agent.run(TASK)

    assert result["success"] is False

    assert agent.uav_simulation_tool.execute.call_count == 1


def test_agent_rejects_unsupported_repair_tool():

    agent = make_agent()

    agent.llm_adapter.generate.side_effect = [
        make_plan(),
        json.dumps({
            "actions": [
                {
                    "tool": "unsupported_tool",
                    "inputs": {}
                }
            ]
        })
    ]

    agent.uav_simulation_tool.execute.return_value = (
        make_startup(False)
    )

    result = agent.run(TASK)

    assert result["success"] is False

    assert agent.uav_simulation_tool.execute.call_count == 1


def test_execution_repair_can_be_disabled():

    agent = make_agent(
        enable_execution_repair=False
    )

    agent.uav_simulation_tool.execute.side_effect = [
        make_startup(False),
        make_startup(True)
    ]

    result = agent.run(TASK)

    assert result["success"] is True

    assert result["iterations"] == 2

    assert agent.llm_adapter.generate.call_count == 1

    calls = agent.uav_simulation_tool.execute.call_args_list

    assert calls[0].args[0] == calls[1].args[0]


def test_agent_cleans_up_after_unexpected_exception():

    agent = make_agent()

    agent.uav_simulation_tool.execute.side_effect = (
        RuntimeError("Unexpected simulator failure.")
    )

    with pytest.raises(
        RuntimeError,
        match="Unexpected simulator failure."
    ):

        agent.run(TASK)

    assert agent.uav_simulation_tool.stop.call_count == 2


def test_agent_cleans_up_after_keyboard_interrupt():

    agent = make_agent()

    agent.uav_simulation_tool.wait_for_initialization.side_effect = (
        KeyboardInterrupt()
    )

    with pytest.raises(KeyboardInterrupt):

        agent.run(TASK)

    assert agent.uav_simulation_tool.stop.call_count == 2


def test_successful_repair_synchronizes_simulation_state():

    agent = make_agent()

    agent.uav_simulation_tool.verify.side_effect = [
        make_verification(False),
        make_verification(True)
    ]

    result = agent.run(TASK)

    assert result["success"] is True

    assert agent.simulation_state.get_state() == {
        "world_name": "repair_lab",
        "vehicles": ["x500_0"],
        "running": True
    }
