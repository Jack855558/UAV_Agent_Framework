from agent.repair import RepairPromptBuilder, ExecutionRepairPromptBuilder

def test_repair_prompt_has_correct_structure():

    builder = RepairPromptBuilder()

    messages = builder.build(
        task="Create a Gazebo world.",
        previous_response="Invalid response",
        error="Invalid JSON response."
    )

    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"

def test_repair_prompt_contains_original_task():

    builder = RepairPromptBuilder()

    messages = builder.build(
        task="Create a world called research_world.",
        previous_response="Invalid response",
        error="Invalid JSON response."
    )

    assert (
        "Create a world called research_world."
        in messages[1]["content"]
    )

def test_repair_prompt_contains_failure_evidence():

    builder = RepairPromptBuilder()

    messages = builder.build(
        task="Create a Gazebo world.",
        previous_response='{"actions": ["invalid"]}',
        error="Action must be a dictionary."
    )

    assert (
        '{"actions": ["invalid"]}'
        in messages[1]["content"]
    )

    assert (
        "Action must be a dictionary."
        in messages[1]["content"]
    )

def build_execution_repair_messages():

    builder = ExecutionRepairPromptBuilder()

    return builder.build(
        task="Create a world called research_lab.",
        previous_action={
            "tool": "create_gazebo_world",
            "inputs": {
                "world_name": "research_lab"
            }
        },
        observation={
            "success": False,
            "message": "World creation failed."
        },
        verification={
            "success": False,
            "expected": "research_lab",
            "actual": None
        },
        simulation_state={
            "world_name": None,
            "vehicles": [],
            "running": False
        }
    )

def test_execution_repair_prompt_structure():

    messages = build_execution_repair_messages()

    assert len(messages) == 2

    assert messages[0]["role"] == "system"

    assert messages[1]["role"] == "user"

def test_execution_repair_preserves_task():

    messages = build_execution_repair_messages()

    content = messages[1]["content"]

    assert "Create a world called research_lab." in content

def test_execution_repair_contains_failure_evidence():

    messages = build_execution_repair_messages()

    content = messages[1]["content"]

    assert "Previous action:" in content

    assert "create_gazebo_world" in content

    assert "Tool observation:" in content

    assert "World creation failed." in content

    assert "Verification result:" in content

    assert '"actual": null' in content

def test_execution_repair_contains_simulation_state():

    messages = build_execution_repair_messages()

    content = messages[1]["content"]

    assert "Current simulation state:" in content

    assert '"world_name": null' in content

    assert '"vehicles": []' in content

    assert '"running": false' in content