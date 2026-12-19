from agent.tools import Tool

from simulation.gazebo.world_builder import (
    GazeboWorldBuilder
)

from simulation.gazebo.process_manager import (
    GazeboProcessManager
)

from simulation.gazebo.runtime_verifier import (
    GazeboRuntimeVerifier
)

class RealGazeboWorldTool(Tool):

    def __init__(
        self,
        world_builder=None,
        process_manager=None,
        runtime_verifier=None
    ):

        super().__init__(
            name="create_gazebo_world",
            description="Create and launch a real Gazebo world."
        )

        self.world_builder = (
            world_builder
            if world_builder is not None
            else GazeboWorldBuilder()
        )

        self.process_manager = (
            process_manager
            if process_manager is not None
            else GazeboProcessManager()
        )

        
        self.runtime_verifier = (
            runtime_verifier
            if runtime_verifier is not None
            else GazeboRuntimeVerifier(
                partition=self.process_manager.partition
            )
        )

    def execute(self, inputs):

        world_name = inputs.get("world_name")

        if not world_name:

            return {
                "success": False,
                "message": "World name is required."
            }

        if self.process_manager.is_running():

            return {
                "success": False,
                "message": "Gazebo is already running."
            }

        try:

            world_file = self.world_builder.save_world(
                world_name
            )

            pid = self.process_manager.start(
                world_file
            )

        except (ValueError, OSError, RuntimeError) as error:

            return {
                "success": False,
                "message": str(error)
            }

        return {
            "success": True,
            "message": "Gazebo process launched.",
            "world_name": world_name,
            "world_file": str(world_file),
            "pid": pid
        }

    def verify(self, expected_world):

        if not self.process_manager.is_running():

            return {
                "success": False,
                "expected": expected_world,
                "actual": None,
                "message": "Gazebo process is not running."
            }

        result = self.runtime_verifier.wait_for_world(
            expected_world
        )

        if not self.process_manager.is_running():

            return {
                "success": False,
                "expected": expected_world,
                "actual": None,
                "message": "Gazebo terminated during verification."
            }

        return result

    def get_status(self):

        return self.process_manager.get_status()

    def stop(self):

        self.process_manager.stop()