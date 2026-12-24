
import json



def build_tool_instructions(
    tool_name="create_gazebo_world"
):

    if tool_name == "create_uav_simulation":

        return (
            "The supported tool is create_uav_simulation. "
            "Each action must be a JSON object containing "
            "a tool field and an inputs object. "

            "The simulation uses Gazebo and PX4 and "
            "supports between one and three X500 UAVs. "

            "The inputs object must contain a world_name "
            "string using only letters, numbers and "
            "underscores. "

            "vehicle_count is an optional integer "
            "between 1 and 3 and defaults to 1. "

            "spacing_m is an optional number between "
            "1 and 20 metres and defaults to 3.0. "

            "Spacing refers to the horizontal distance "
            "between adjacent UAVs in a straight line. "

            "Convert distances to metres before "
            "generating the configuration. "
            "One foot equals 0.3048 metres. "
            "Ten feet equals 3.048 metres. "

            "Headless is an optional boolean named headless "
            "and defaults to true. "

            "Set headless to false when a graphical "
            "interface is requested. "

            "Use JSON boolean literals true or false, "
            "not quoted strings. "

            "The readiness_timeout input is an optional "
            "positive number no greater than 120 seconds "
            "and defaults to 30 seconds. "

            "Preserve the requested world name, vehicle "
            "count, spacing and graphical preference. "

            "Do not silently reduce the requested vehicle "
            "count or change the requested spacing. "

            "Do not generate unsupported input fields. "
        )

    if tool_name == "create_gazebo_world":

        return (
            "The supported tool is create_gazebo_world. "
            "Each action must be a JSON object containing "
            "a tool field and an inputs object. "
            "The inputs object must contain a world_name "
            "string. "
        )

    raise ValueError("Unsupported repair tool.")



class RepairPromptBuilder:

    def build(
        self,
        task,
        previous_response,
        error,
        tool_name="create_gazebo_world"
    ):

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a UAV simulation plan repair agent. "
                    "Your responsibility is to correct an invalid "
                    "simulation plan. "
                    "Return only valid JSON. "
                    "Generate exactly one action. "
                    + build_tool_instructions(tool_name)
                    + "Preserve the user's original intention."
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
        simulation_state,
        tool_name="create_gazebo_world"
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
                    + build_tool_instructions(tool_name)
                    + "Do not claim that execution succeeded."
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
