import json

from adapters.base import LLMAdapter


class MockLLMAdapter(LLMAdapter):

    def generate(self, messages):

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

        return json.dumps(plan)