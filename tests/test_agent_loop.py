from agent.loop import AgentLoop
from agent.tools import Tool, GazeboWorldTool, ToolRegistry
from adapters.mock import MockLLMAdapter
from adapters.base import LLMAdapter
import pytest


def test_agent_stops_at_max_iterations():

    registry = ToolRegistry()

    registry.register(FaultyGazeboWorldTool())

    agent = AgentLoop(
        max_iterations=3,
        tool_registry=registry
    )

    agent.run("Create a Gazebo world")

    assert agent.iteration == 3

    assert agent.current_plan["status"] == "failed"

    assert agent.last_verification["success"] is False


def test_agent_creates_plan():

    agent = AgentLoop()

    plan = agent.plan("Create a three-drone swarm")

    assert plan["task"] == "Create a three-drone swarm"
    assert plan["status"] == "pending"

    assert len(plan["actions"]) == 1

    assert plan["actions"][0]["tool"] == "create_gazebo_world"

    assert plan["actions"][0]["inputs"] == {
        "world_name": "test_world"
    }


def test_agent_can_execute_registered_tool():

    registry = ToolRegistry()

    registry.register(GazeboWorldTool())

    agent = AgentLoop(tool_registry=registry)

    result = agent.act({
        "tool": "create_gazebo_world",
        "inputs": {
            "world_name": "swarm_test"
        }
    })

    assert result["success"] is True
    assert "swarm_test" in result["message"]


def test_agent_handles_unknown_tool():

    registry = ToolRegistry()

    agent = AgentLoop(tool_registry=registry)

    result = agent.act({
        "tool": "unknown_tool",
        "inputs": {}
    })

    assert result["success"] is False


def test_agent_observes_tool_result():

    agent = AgentLoop()

    tool_result = {
        "success": True,
        "message": "Tool executed."
    }

    observation = agent.observe(tool_result)

    assert observation == tool_result
    assert agent.last_observation == tool_result


def test_verification_passes_with_correct_vehicle_count():

    agent = AgentLoop()

    simulation_state = {
        "vehicles": ["drone_1", "drone_2", "drone_3"]
    }

    result = agent.verify(simulation_state, 3)

    assert result["success"] is True
    assert result["actual"] == 3


def test_verification_fails_with_incorrect_vehicle_count():

    agent = AgentLoop()

    simulation_state = {
        "vehicles": ["drone_1", "drone_2"]
    }

    result = agent.verify(simulation_state, 3)

    assert result["success"] is False
    assert result["expected"] == 3
    assert result["actual"] == 2


def test_repair_not_needed_when_verification_succeeds():

    agent = AgentLoop()

    result = agent.repair({
        "success": True
    })

    assert result["status"] == "success"
    assert agent.iteration == 0


def test_repair_allows_retry_after_failure():

    agent = AgentLoop(max_iterations=5)

    result = agent.repair({
        "success": False
    })

    assert result["status"] == "retry"
    assert agent.iteration == 0


def test_repair_stops_at_iteration_limit():

    agent = AgentLoop(max_iterations=2)

    agent.iteration = 2

    result = agent.repair({
        "success": False
    })

    assert result["status"] == "failed"
    assert agent.iteration == 2

def test_agent_runs_plan_and_observes_result():

    agent = AgentLoop()

    result = agent.run("Create a Gazebo world")

    assert result["success"] is True

    assert result["observation"]["message"] == \
        "World 'test_world' created successfully."

    assert agent.last_observation == result["observation"]

    assert result["task"] == "Create a Gazebo world"

def test_agent_can_access_simulation_state():

    agent = AgentLoop()

    agent.run("Create a Gazebo world")

    state = agent.simulation_state.get_state()

    assert state["world_name"] == "test_world"

def test_agent_verifies_created_world():

    agent = AgentLoop()

    agent.run("Create a Gazebo world")

    assert agent.last_verification["success"] is True

    assert agent.last_verification["expected"] == "test_world"

    assert agent.last_verification["actual"] == "test_world"

class FaultyGazeboWorldTool(Tool):

    def __init__(self):
        super().__init__(
            name="create_gazebo_world",
            description="A deliberately faulty test tool."
        )

    def execute(self, inputs):

        return {
            "success": True,
            "message": "World created successfully."
        }

def test_agent_detects_incorrect_simulation_state():

    registry = ToolRegistry()

    registry.register(FaultyGazeboWorldTool())

    agent = AgentLoop(tool_registry=registry)

    agent.run("Create a Gazebo world")

    assert agent.last_observation["success"] is True

    assert agent.last_verification["success"] is False

    assert agent.last_verification["expected"] == "test_world"

    assert agent.last_verification["actual"] is None

class TemporaryFaultGazeboWorldTool(GazeboWorldTool):

    def __init__(self, simulation_state):
        super().__init__(simulation_state)
        self.attempts = 0

    def execute(self, inputs):

        self.attempts += 1

        if self.attempts == 1:
            return {
                "success": True,
                "message": "World created successfully."
            }

        return super().execute(inputs)

def test_agent_recovers_from_temporary_failure():

    registry = ToolRegistry()

    agent = AgentLoop(
        max_iterations=5,
        tool_registry=registry
    )

    tool = TemporaryFaultGazeboWorldTool(
        agent.simulation_state
    )

    registry.register(tool)

    agent.run("Create a Gazebo world")

    assert agent.iteration == 2

    assert tool.attempts == 2

    assert agent.current_plan["status"] == "success"

    assert agent.last_verification["success"] is True

    assert agent.simulation_state.get_state()["world_name"] == "test_world"

def test_agent_builds_successful_result():

    agent = AgentLoop(max_iterations=5)

    agent.run("Create a Gazebo world")

    result = agent.build_result()

    assert result["task"] == "Create a Gazebo world"
    assert result["success"] is True
    assert result["status"] == "success"
    assert result["iterations"] == 1
    assert result["observation"]["success"] is True
    assert result["verification"]["success"] is True

def test_agent_builds_failed_result():

    registry = ToolRegistry()

    registry.register(FaultyGazeboWorldTool())

    agent = AgentLoop(
        max_iterations=3,
        tool_registry=registry
    )

    agent.run("Create a Gazebo world")

    result = agent.build_result()

    assert result["success"] is False
    assert result["status"] == "failed"
    assert result["iterations"] == 3
    assert result["observation"]["success"] is True
    assert result["verification"]["success"] is False

def test_agent_records_iteration():

    agent = AgentLoop()

    agent.iteration = 1

    action = {
        "tool": "create_gazebo_world",
        "inputs": {
            "world_name": "test_world"
        }
    }

    observation = {
        "success": True
    }

    verification = {
        "success": False
    }

    repair_result = {
        "status": "retry"
    }

    agent.record_iteration(
        action,
        observation,
        verification,
        repair_result
    )

    assert len(agent.execution_history) == 1

    record = agent.execution_history[0]

    assert record["iteration"] == 1
    assert record["action"] == action
    assert record["observation"] == observation
    assert record["verification"] == verification
    assert record["repair"] == repair_result

def test_agent_returns_verified_failure():

    registry = ToolRegistry()

    registry.register(FaultyGazeboWorldTool())

    agent = AgentLoop(
        max_iterations=3,
        tool_registry=registry
    )

    result = agent.run("Create a Gazebo world")

    assert result["success"] is False
    assert result["status"] == "failed"
    assert result["iterations"] == 3

    assert result["observation"]["success"] is True
    assert result["verification"]["success"] is False

def test_agent_returns_execution_history():

    registry = ToolRegistry()

    agent = AgentLoop(
        max_iterations=5,
        tool_registry=registry
    )

    tool = TemporaryFaultGazeboWorldTool(
        agent.simulation_state
    )

    registry.register(tool)

    result = agent.run("Create a Gazebo world")

    history = result["history"]

    assert len(history) == 2

    assert history[0]["iteration"] == 1
    assert history[0]["verification"]["success"] is False
    assert history[0]["repair"]["status"] == "retry"

    assert history[1]["iteration"] == 2
    assert history[1]["verification"]["success"] is True
    assert history[1]["repair"]["status"] == "success"

    assert result["success"] is True

def test_agent_resets_execution_history():

    agent = AgentLoop()

    first_result = agent.run("Create first world")

    second_result = agent.run("Create second world")

    assert len(first_result["history"]) == 1
    assert len(second_result["history"]) == 1

    assert len(agent.execution_history) == 1

def test_action_succeeds_when_both_checks_pass():

    agent = AgentLoop()

    observation = {"success": True}
    verification = {"success": True}

    assert agent.is_action_successful(
        observation, verification
    ) is True

def test_action_fails_when_observation_fails():

    agent = AgentLoop()

    observation = {"success": False}
    verification = {"success": True}

    assert agent.is_action_successful(
        observation, verification
    ) is False

def test_action_fails_when_verification_fails():

    agent = AgentLoop()

    observation = {"success": True}
    verification = {"success": False}

    assert agent.is_action_successful(
        observation, verification
    ) is False

def test_action_fails_when_information_is_missing():

    agent = AgentLoop()

    assert agent.is_action_successful(
        None, {"success": True}
    ) is False

    assert agent.is_action_successful(
        {"success": True}, None
    ) is False

class FailedExecutionGazeboWorldTool(GazeboWorldTool):

    def execute(self, inputs):

        self.simulation_state.create_world(
            inputs["world_name"]
        )

        return {
            "success": False,
            "message": "World creation failed."
        }

def test_agent_rejects_failed_execution():

    registry = ToolRegistry()

    agent = AgentLoop(
        max_iterations=3,
        tool_registry=registry
    )

    tool = FailedExecutionGazeboWorldTool(
        agent.simulation_state
    )

    registry.register(tool)

    result = agent.run("Create a Gazebo world")

    assert result["observation"]["success"] is False

    assert result["verification"]["success"] is False

    assert result["success"] is False

    assert result["status"] == "failed"

    assert result["iterations"] == 3

def test_agent_history_preserves_original_action():

    agent = AgentLoop()

    agent.iteration = 1

    action = {
        "tool": "create_gazebo_world",
        "inputs": {
            "world_name": "original_world"
        }
    }

    agent.record_iteration(
        action,
        {"success": True},
        {"success": False},
        {"status": "retry"}
    )

    action["inputs"]["world_name"] = "modified_world"

    record = agent.execution_history[0]

    assert record["action"]["inputs"]["world_name"] == "original_world"

def test_agent_result_is_independent():

    agent = AgentLoop()

    result = agent.run("Create a Gazebo world")

    result["history"][0]["action"]["inputs"]["world_name"] = "modified_world"

    result["observation"]["success"] = False

    assert agent.execution_history[0]["action"]["inputs"]["world_name"] == "test_world"

    assert agent.last_observation["success"] is True

def test_agent_resets_simulation_between_tasks():

    agent = AgentLoop(max_iterations=3)

    first_result = agent.run("Create a Gazebo world")

    assert first_result["success"] is True

    agent.tool_registry.register(
        FaultyGazeboWorldTool()
    )

    second_result = agent.run("Create another world")

    assert second_result["success"] is False

    assert second_result["verification"]["actual"] is None

    assert agent.simulation_state.world_name is None

def test_agent_creates_plan_using_llm():

    adapter = MockLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    plan = agent.plan("Create a Gazebo world.")

    assert plan["status"] == "pending"

    assert plan["actions"][0]["tool"] == "create_gazebo_world"

    assert plan["actions"][0]["inputs"]["world_name"] == "research_world"

def test_agent_executes_llm_generated_plan():

    adapter = MockLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    result = agent.run("Create a Gazebo world.")

    assert result["success"] is True

    assert result["iterations"] == 1

    assert result["verification"]["success"] is True

    assert agent.simulation_state.world_name == "research_world"

class InvalidLLMAdapter(LLMAdapter):

    def generate(self, messages):

        return "This is not valid JSON."

def test_agent_rejects_invalid_llm_plan():

    adapter = InvalidLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    result = agent.run("Create a Gazebo world.")

    assert result["success"] is False

    assert result["status"] == "failed"

    assert result["iterations"] == 0

    assert result["observation"]["message"] == "Invalid JSON response."

    assert agent.simulation_state.world_name is None

class RepairableLLMAdapter:

    def __init__(self):

        self.calls = 0
        self.received_messages = []

    def generate(self, messages):

        self.calls += 1
        self.received_messages.append(messages)

        if self.calls == 1:

            return '{"actions": ["invalid_action"]}'

        return (
            '{"actions": ['
            '{"tool": "create_gazebo_world", '
            '"inputs": {"world_name": "repair_world"}}'
            ']}'
        )

def test_agent_repairs_invalid_plan():

    adapter = RepairableLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    result = agent.run(
        "Create a world called repair_world."
    )

    assert result["success"] is True
    assert adapter.calls == 2
    assert result["iterations"] == 1

    assert (
        result["verification"]["actual"]
        == "repair_world"
    )

def test_agent_provides_planning_feedback():

    adapter = RepairableLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    agent.run("Create a world called repair_world.")

    repair_messages = adapter.received_messages[1]

    repair_content = repair_messages[1]["content"]

    assert "Action must be a dictionary." in repair_content

    assert "invalid_action" in repair_content

    assert "Create a world called repair_world." in repair_content

class AlwaysInvalidLLMAdapter:

    def __init__(self):

        self.calls = 0

    def generate(self, messages):

        self.calls += 1

        return "Invalid JSON."

def test_agent_respects_plan_repair_limit():

    adapter = AlwaysInvalidLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    result = agent.run("Create a Gazebo world.")

    assert result["success"] is False
    assert result["status"] == "failed"
    assert result["iterations"] == 0

    assert adapter.calls == 3

    assert agent.simulation_state.world_name is None

def test_agent_records_planning_repair_history():

    adapter = RepairableLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    result = agent.run(
        "Create a world called repair_world."
    )

    history = result["planning_history"]

    assert len(history) == 2

    assert history[0]["attempt"] == 1
    assert history[0]["success"] is False
    assert history[0]["error"] == (
        "Action must be a dictionary."
    )

    assert history[1]["attempt"] == 2
    assert history[1]["success"] is True
    assert history[1]["error"] is None

def test_agent_records_failed_planning_history():

    adapter = AlwaysInvalidLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    result = agent.run("Create a Gazebo world.")

    history = result["planning_history"]

    assert result["success"] is False
    assert len(history) == 3

    assert all(
        entry["success"] is False
        for entry in history
    )

    assert result["history"] == []

def test_planning_history_resets_between_runs():

    adapter = RepairableLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    first_result = agent.run(
        "Create a world called repair_world."
    )

    second_result = agent.run(
        "Create a world called repair_world."
    )

    assert len(first_result["planning_history"]) == 2

    assert len(second_result["planning_history"]) == 1

    assert len(agent.planning_history) == 1

def test_planning_history_is_independent():

    adapter = RepairableLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    result = agent.run(
        "Create a world called repair_world."
    )

    result["planning_history"][0]["success"] = True

    assert agent.planning_history[0]["success"] is False

def test_agent_can_disable_planning_repair():

    adapter = RepairableLLMAdapter()

    agent = AgentLoop(
        llm_adapter=adapter,
        max_plan_repairs=0
    )

    result = agent.run(
        "Create a world called repair_world."
    )

    assert result["success"] is False
    assert adapter.calls == 1
    assert result["iterations"] == 0
    assert len(result["planning_history"]) == 1

def test_agent_allows_one_planning_repair():

    adapter = RepairableLLMAdapter()

    agent = AgentLoop(
        llm_adapter=adapter,
        max_plan_repairs=1
    )

    result = agent.run(
        "Create a world called repair_world."
    )

    assert result["success"] is True
    assert adapter.calls == 2
    assert len(result["planning_history"]) == 2

def test_agent_rejects_negative_repair_budget():

    with pytest.raises(ValueError):

        AgentLoop(max_plan_repairs=-1)

class RestrictedWorldTool(GazeboWorldTool):

    def execute(self, inputs):

        if inputs.get("world_name") == "invalid_world":

            return {
                "success": False,
                "message": (
                    "The world name invalid_world "
                    "is not permitted."
                )
            }

        return super().execute(inputs)

class ExecutionRepairLLMAdapter:

    def __init__(self):

        self.calls = 0
        self.received_messages = []

    def generate(self, messages):

        self.calls += 1

        self.received_messages.append(messages)

        if self.calls == 1:

            return (
                '{"actions": ['
                '{"tool": "create_gazebo_world", '
                '"inputs": {"world_name": "invalid_world"}}'
                ']}'
            )

        return (
            '{"actions": ['
            '{"tool": "create_gazebo_world", '
            '"inputs": {"world_name": "research_world"}}'
            ']}'
        )

def test_agent_repairs_execution_failure():

    adapter = ExecutionRepairLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    agent.tool_registry.register(
        RestrictedWorldTool(agent.simulation_state)
    )

    result = agent.run(
        "Create a world called research_world."
    )

    assert result["success"] is True

    assert result["iterations"] == 2

    assert adapter.calls == 2

    assert (
        agent.simulation_state.world_name
        == "research_world"
    )

def test_agent_provides_execution_failure_feedback():

    adapter = ExecutionRepairLLMAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    agent.tool_registry.register(
        RestrictedWorldTool(agent.simulation_state)
    )

    agent.run(
        "Create a world called research_world."
    )

    repair_content = (
        adapter.received_messages[1][1]["content"]
    )

    assert "invalid_world" in repair_content

    assert "is not permitted" in repair_content

    assert "Verification result:" in repair_content

    assert "Current simulation state:" in repair_content

    assert (
        "Create a world called research_world."
        in repair_content
    )

def test_agent_can_disable_execution_repair():

    adapter = ExecutionRepairLLMAdapter()

    agent = AgentLoop(
        llm_adapter=adapter,
        max_iterations=3,
        enable_execution_repair=False
    )

    agent.tool_registry.register(
        RestrictedWorldTool(agent.simulation_state)
    )

    result = agent.run(
        "Create a world called research_world."
    )

    assert result["success"] is False

    assert result["iterations"] == 3

    assert adapter.calls == 1

class InvalidExecutionRepairAdapter:

    def __init__(self):

        self.calls = 0

    def generate(self, messages):

        self.calls += 1

        if self.calls == 1:

            return (
                '{"actions": ['
                '{"tool": "create_gazebo_world", '
                '"inputs": {"world_name": "invalid_world"}}'
                ']}'
            )

        return "This is not valid JSON."

def test_agent_rejects_invalid_execution_repair():

    adapter = InvalidExecutionRepairAdapter()

    agent = AgentLoop(llm_adapter=adapter)

    agent.tool_registry.register(
        RestrictedWorldTool(agent.simulation_state)
    )

    result = agent.run(
        "Create a world called research_world."
    )

    assert result["success"] is False

    assert result["status"] == "failed"

    assert result["iterations"] == 1

    assert adapter.calls == 2

    assert agent.simulation_state.world_name is None

class UnsuccessfulExecutionRepairAdapter:

    def __init__(self):

        self.calls = 0

    def generate(self, messages):

        self.calls += 1

        return (
            '{"actions": ['
            '{"tool": "create_gazebo_world", '
            '"inputs": {"world_name": "invalid_world"}}'
            ']}'
        )

def test_agent_respects_execution_repair_limit():

    adapter = UnsuccessfulExecutionRepairAdapter()

    agent = AgentLoop(
        llm_adapter=adapter,
        max_iterations=3
    )

    agent.tool_registry.register(
        RestrictedWorldTool(agent.simulation_state)
    )

    result = agent.run(
        "Create a world called research_world."
    )

    assert result["success"] is False

    assert result["iterations"] == 3

    assert adapter.calls == 3

    assert len(result["history"]) == 3

class CountingSuccessfulAdapter(MockLLMAdapter):

    def __init__(self):

        self.calls = 0

    def generate(self, messages):

        self.calls += 1

        return super().generate(messages)

def test_agent_avoids_unnecessary_execution_repair():

    adapter = CountingSuccessfulAdapter()

    agent = AgentLoop(
        llm_adapter=adapter,
        enable_execution_repair=True
    )

    result = agent.run(
        "Create a world called research_world."
    )

    assert result["success"] is True

    assert result["iterations"] == 1

    assert adapter.calls == 1


