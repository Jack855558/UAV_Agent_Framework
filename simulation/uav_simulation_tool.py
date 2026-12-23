import re
import math
from agent.tools import Tool
from simulation.coordinator import SimulationCoordinator
import time


class UAVSimulationTool(Tool):

    def __init__(self, coordinator=None):

        super().__init__(
            name="create_uav_simulation",
            description=(
                "Create a Gazebo and PX4 simulation "
                "containing one X500 UAV."
            )
        )

        self.coordinator = (
            coordinator
            if coordinator is not None
            else SimulationCoordinator()
        )

    def execute(self, inputs):

        raise NotImplementedError(
            "UAV simulation execution is not implemented yet."
        )


    def validate_inputs(self, inputs):

        if not isinstance(inputs, dict):

            raise ValueError(
                "Simulation inputs must be a dictionary."
            )

        allowed_inputs = {
            "world_name",
            "headless",
            "readiness_timeout"
        }

        if set(inputs) - allowed_inputs:

            raise ValueError(
                "Unsupported simulation inputs."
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
                "Headless must be a boolean."
            )

        readiness_timeout = inputs.get(
            "readiness_timeout",
            30
        )

        if (
            isinstance(readiness_timeout, bool)
            or not isinstance(
                readiness_timeout,
                (int, float)
            )
            or not 0 < readiness_timeout <= 120
            or not math.isfinite(readiness_timeout)
        ):

            raise ValueError(
                "Readiness timeout must be positive "
                "and no greater than 120 seconds."
            )

        return {
            "world_name": world_name,
            "headless": headless,
            "readiness_timeout": readiness_timeout
        }


    def execute(self, inputs):

        try:

            configuration = self.validate_inputs(
                inputs
            )

        except ValueError as error:

            return {
                "success": False,
                "stage": "validation",
                "message": str(error)
            }

        try:

            result = self.coordinator.start(
                world_name=configuration["world_name"],
                headless=configuration["headless"],
                readiness_timeout=configuration[
                    "readiness_timeout"
                ]
            )

        except (ValueError, OSError, RuntimeError) as error:

            return {
                "success": False,
                "stage": "startup",
                "world_name": configuration["world_name"],
                "message": str(error),
                "cleanup_errors": list(
                    getattr(error, "__notes__", [])
                )
            }

        return {
            **result,
            "stage": "startup"
        }


    def verify(
        self,
        expected_world,
        required_topics=None,
        required_sensors=None,
        sample_interval=1.0
    ):

        if (
            not isinstance(expected_world, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_]+",
                expected_world
            )
        ):

            return {
                "success": False,
                "stage": "verification",
                "checks": {},
                "failed_checks": [],
                "message": "Invalid expected world name."
            }

        try:

            result = self.coordinator.verify_simulation(
                expected_world=expected_world,
                expected_vehicle="x500_0",
                expected_count=1,
                model_type="x500",
                required_topics=required_topics,
                required_sensors=required_sensors,
                sample_interval=sample_interval
            )

        except (ValueError, OSError, RuntimeError) as error:

            return {
                "success": False,
                "stage": "verification",
                "checks": {},
                "failed_checks": [],
                "error_type": type(error).__name__,
                "message": str(error)
            }

        return {
            **result,
            "stage": "verification"
        }


    def is_running(self):

        return self.coordinator.is_running()

    def get_status(self):

        return self.coordinator.get_status()

    def stop(self):

        self.coordinator.stop()


    def wait_for_initialization(
        self,
        duration=20.0,
        poll_interval=1.0
    ):

        if (
            isinstance(duration, bool)
            or not isinstance(duration, (int, float))
            or not 0 <= duration <= 120
            or not math.isfinite(duration)
        ):

            raise ValueError(
                "Initialization duration must be "
                "between 0 and 120 seconds."
            )

        if (
            isinstance(poll_interval, bool)
            or not isinstance(
                poll_interval,
                (int, float)
            )
            or not 0 < poll_interval <= 120
            or not math.isfinite(poll_interval)
        ):

            raise ValueError(
                "Polling interval must be positive "
                "and no greater than 120 seconds."
            )

        start_time = time.monotonic()

        deadline = start_time + duration

        while True:

            if not self.is_running():

                return {
                    "success": False,
                    "stage": "initialization",
                    "elapsed_seconds": (
                        time.monotonic() - start_time
                    ),
                    "message": (
                        "Simulation terminated during "
                        "initialization."
                    )
                }

            remaining = deadline - time.monotonic()

            if remaining <= 0:

                return {
                    "success": True,
                    "stage": "initialization",
                    "elapsed_seconds": (
                        time.monotonic() - start_time
                    ),
                    "message": (
                        "Initialization waiting period "
                        "completed."
                    )
                }

            time.sleep(
                min(poll_interval, remaining)
            )

    