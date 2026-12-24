import json
import re
import math

class PlanParser:

    def parse(self, response):

        try:
            return json.loads(response)

        except json.JSONDecodeError as error:

            raise ValueError("Invalid JSON response.") from error


class PlanValidator:

    def validate(self, plan, available_tools):

        if not isinstance(plan, dict):
            raise ValueError("Plan must be a dictionary.")

        actions = plan.get("actions")

        if not isinstance(actions, list) or not actions:
            raise ValueError("Plan must contain actions.")

        if len(actions) != 1:
            raise ValueError("Only single-action plans are supported.")

        for action in actions:

            if not isinstance(action, dict):
                raise ValueError("Action must be a dictionary.")

            tool = action.get("tool")
            inputs = action.get("inputs")

            if not isinstance(tool, str) or tool not in available_tools:
                raise ValueError("Unknown tool.")

            if not isinstance(inputs, dict):
                raise ValueError("Action inputs must be a dictionary.")

            if tool == "create_gazebo_world":

                world_name = inputs.get("world_name")

                if not isinstance(world_name, str) or not world_name.strip():
                    raise ValueError("Valid world name is required.")
                
            elif tool == "create_uav_simulation":

                self.validate_uav_inputs(inputs)


        return True

    
    
    def validate_uav_inputs(self, inputs):

        allowed_inputs = {
            "world_name",
            "headless",
            "readiness_timeout",
            "vehicle_count",
            "spacing_m"
        }

        if set(inputs) - allowed_inputs:

            raise ValueError(
                "Unsupported UAV simulation inputs."
            )

        world_name = inputs.get("world_name")

        if (
            not isinstance(world_name, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_]+",
                world_name
            )
        ):

            raise ValueError(
                "Invalid simulation world name."
            )

        headless = inputs.get("headless", True)

        if not isinstance(headless, bool):

            raise ValueError(
                "Headless must be a boolean. "
                "Use the JSON literals true or false "
                "without quotation marks. "
                'For example, "headless": false is valid, '
                'but "headless": "false" is invalid.'
            )

        readiness_timeout = inputs.get(
            "readiness_timeout",
            30
        )

        if (
            isinstance(readiness_timeout, bool)
            or not isinstance(
                readiness_timeout, (int, float)
            )
            or not 0 < readiness_timeout <= 120
            or not math.isfinite(readiness_timeout)
        ):

            raise ValueError(
                "Readiness timeout must be positive "
                "and no greater than 120 seconds."
            )

        vehicle_count = inputs.get(
            "vehicle_count",
            1
        )

        if (
            type(vehicle_count) is not int
            or not 1 <= vehicle_count <= 3
        ):

            raise ValueError(
                "Vehicle count must be an integer "
                "between 1 and 3."
            )

        spacing_m = inputs.get(
            "spacing_m",
            3.0
        )

        if (
            isinstance(spacing_m, bool)
            or not isinstance(spacing_m, (int, float))
            or not math.isfinite(spacing_m)
            or not 1 <= spacing_m <= 20
        ):

            raise ValueError(
                "Spacing must be between "
                "1 and 20 metres."
            )
