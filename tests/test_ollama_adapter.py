from unittest.mock import patch

from adapters.base import LLMAdapter
from adapters.ollama_adapter import OllamaAdapter


def test_ollama_adapter_implements_interface():

    adapter = OllamaAdapter()

    assert isinstance(adapter, LLMAdapter)


def test_ollama_adapter_generates_response():

    adapter = OllamaAdapter()

    messages = [
        {
            "role": "user",
            "content": "Create a Gazebo world."
        }
    ]

    with patch(
        "adapters.ollama_adapter.requests.post"
    ) as mock_post:

        mock_post.return_value.json.return_value = {
            "message": {
                "content": '{"world_name": "research_world"}'
            }
        }

        response = adapter.generate(messages)

        assert response == '{"world_name": "research_world"}'

        mock_post.assert_called_once_with(
            "http://192.168.64.1:11434/api/chat",
            json={
                "model": "qwen2.5:3b",
                "messages": messages,
                "stream": False,
                "format": "json",
                "options": {
                    "temperature": 0
                }
            },
            timeout=120
        )

        mock_post.return_value.raise_for_status.assert_called_once()