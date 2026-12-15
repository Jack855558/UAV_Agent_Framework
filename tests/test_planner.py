from agent.planner import PlanParser
from adapters.mock import MockLLMAdapter
import pytest
from agent.planner import PlanValidator


def test_parser_converts_json_to_dictionary():

    parser = PlanParser()

    response = '{"actions": []}'

    plan = parser.parse(response)

    assert isinstance(plan, dict)
    assert plan["actions"] == []


def test_parser_handles_mock_llm_response():

    adapter = MockLLMAdapter()
    parser = PlanParser()

    messages = [
        {
            "role": "user",
            "content": "Create a Gazebo world."
        }
    ]

    response = adapter.generate(messages)

    plan = parser.parse(response)

    assert len(plan["actions"]) == 1

    assert plan["actions"][0]["tool"] == "create_gazebo_world"

    assert plan["actions"][0]["inputs"]["world_name"] == "research_world"

def test_validator_accepts_valid_plan():

    validator = PlanValidator()

    plan = {
        "actions": [
            {
                "tool": "create_gazebo_world",
                "inputs": {
                    "world_name": "research_world"
                }
            }
        ]
    }

    assert validator.validate(
        plan, ["create_gazebo_world"]
    ) is True

def test_validator_rejects_unknown_tool():

    validator = PlanValidator()

    plan = {
        "actions": [
            {
                "tool": "unknown_tool",
                "inputs": {}
            }
        ]
    }

    with pytest.raises(ValueError, match="Unknown tool"):

        validator.validate(
            plan, ["create_gazebo_world"]
        )

def test_validator_rejects_missing_world_name():

    validator = PlanValidator()

    plan = {
        "actions": [
            {
                "tool": "create_gazebo_world",
                "inputs": {}
            }
        ]
    }

    with pytest.raises(ValueError, match="Valid world name"):

        validator.validate(
            plan, ["create_gazebo_world"]
        )

def test_validator_rejects_empty_plan():

    validator = PlanValidator()

    plan = {"actions": []}

    with pytest.raises(ValueError, match="Plan must contain actions"):

        validator.validate(
            plan, ["create_gazebo_world"]
        )

def test_parser_rejects_invalid_json():

    parser = PlanParser()

    response = "This is not valid JSON."

    with pytest.raises(ValueError, match="Invalid JSON response"):

        parser.parse(response)