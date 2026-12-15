import pytest
import json

from adapters.base import LLMAdapter
from adapters.mock import MockLLMAdapter


def test_base_adapter_cannot_be_instantiated():

    with pytest.raises(TypeError):

        LLMAdapter()


def test_mock_adapter_implements_interface():

    adapter = MockLLMAdapter()

    assert isinstance(adapter, LLMAdapter)


def test_mock_adapter_generates_response():

    adapter = MockLLMAdapter()

    messages = [
        {
            "role": "user",
            "content": "Create a Gazebo world."
        }
    ]

    response = adapter.generate(messages)

    assert isinstance(response, str)

    plan = json.loads(response)

    assert len(plan["actions"]) == 1

    assert plan["actions"][0]["tool"] == "create_gazebo_world"

    assert plan["actions"][0]["inputs"]["world_name"] == "research_world"