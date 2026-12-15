from agent.repair import RepairPromptBuilder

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