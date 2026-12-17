import json

class RepairPromptBuilder:

    def build(self, task, previous_response, error):

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a UAV simulation plan repair agent. "
                    "Your responsibility is to correct an invalid "
                    "simulation plan. "
                    "Return only valid JSON. "
                    "Generate exactly one action. "
                    "The supported tool is create_gazebo_world. "
                    "Each action must be a JSON object containing "
                    "a tool field and an inputs object. "
                    "The inputs object must contain a world_name "
                    "string. "
                    "Preserve the user's original intention."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Original task:\n{task}\n\n"
                    f"Previous response:\n{previous_response}\n\n"
                    f"Validation error:\n{error}\n\n"
                    "Correct the previous response."
                )
            }
        ]

        return messages

class ExecutionRepairPromptBuilder:

    def build(
        self,
        task,
        previous_action,
        observation,
        verification,
        simulation_state
    ):

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a UAV simulation execution "
                    "repair agent. "
                    "Analyze the failed simulation action "
                    "and its execution feedback. "
                    "Generate a corrected simulation plan. "
                    "Preserve the user's original intention. "
                    "Return only valid JSON. "
                    "Generate exactly one action. "
                    "The supported tool is create_gazebo_world. "
                    "Each action must contain a tool field "
                    "and an inputs object. "
                    "The inputs object must contain "
                    "a world_name string. "
                    "Do not claim that execution succeeded."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Original task:\n{task}\n\n"

                    f"Previous action:\n"
                    f"{json.dumps(previous_action)}\n\n"

                    f"Tool observation:\n"
                    f"{json.dumps(observation)}\n\n"

                    f"Verification result:\n"
                    f"{json.dumps(verification)}\n\n"

                    f"Current simulation state:\n"
                    f"{json.dumps(simulation_state)}\n\n"

                    "Generate a corrected plan based "
                    "on the failure evidence."
                )
            }
        ]

        return messages