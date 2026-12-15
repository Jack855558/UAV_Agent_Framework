from simulation.state import SimulationState

class Tool:

    def __init__(self, name, description):
        self.name = name
        self.description = description

    def execute(self, inputs):
        """
        Execute the tool using the provided inputs.
        """
        raise NotImplementedError(
            "Each tool must implement its own execute method."
        )


class GazeboWorldTool(Tool):

    def __init__(self, simulation_state=None):
        super().__init__(
            name="create_gazebo_world",
            description="Creates a Gazebo simulation world."
        )

        self.simulation_state = (
            simulation_state
            if simulation_state is not None
            else SimulationState()
        )

    def execute(self, inputs):

        world_name = inputs.get("world_name")

        if not world_name:
            return {
                "success": False,
                "message": "World name is required."
            }

        self.simulation_state.create_world(world_name)

        return {
            "success": True,
            "message": f"World '{world_name}' created successfully."
        }

class ToolRegistry:

    def __init__(self):
        self.tools = {}

    def register(self, tool):
        self.tools[tool.name] = tool

    def execute(self, tool_name, inputs):

        tool = self.tools.get(tool_name)

        if tool is None:
            return {
                "success": False,
                "message": f"Tool '{tool_name}' not found."
            }

        return tool.execute(inputs)
