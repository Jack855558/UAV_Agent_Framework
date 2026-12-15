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