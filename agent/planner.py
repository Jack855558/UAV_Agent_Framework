import json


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

        return True