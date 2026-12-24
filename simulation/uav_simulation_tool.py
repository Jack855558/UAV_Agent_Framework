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
                "containing between one and five X500 UAVs."
            )
        )

        self.coordinator = (
            coordinator
            if coordinator is not None
            else SimulationCoordinator()
        )

    
    def validate_inputs(self, inputs):

        if not isinstance(inputs, dict):

            raise ValueError(
                "Simulation inputs must be a dictionary."
            )

        allowed_inputs = {
            "world_name",
            "headless",
            "readiness_timeout",
            "vehicle_count",
            "spacing_m"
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
                readiness_timeout, (int, float)
            )
            or not 0 < readiness_timeout <= 120
            or not math.isfinite(readiness_timeout)
        ):

            raise ValueError(
                "Readiness timeout must be positive "
                "and no greater than 120 seconds."
            )

        vehicle_count = inputs.get("vehicle_count", 1)
        spacing_m = inputs.get("spacing_m", 3.0)

        if (
            type(vehicle_count) is not int
            or not 1 <= vehicle_count <= 3
        ):

            raise ValueError(
                "Vehicle count must be between 1 and 3."
            )

        if (
            isinstance(spacing_m, bool)
            or not isinstance(spacing_m, (int, float))
            or not math.isfinite(spacing_m)
            or not 1 <= spacing_m <= 20
        ):

            raise ValueError(
                "Spacing must be between 1 and 20 metres."
            )

        configuration = {
            "world_name": world_name,
            "headless": headless,
            "readiness_timeout": readiness_timeout
        }

        if "vehicle_count" in inputs or "spacing_m" in inputs:

            configuration["vehicle_count"] = vehicle_count
            configuration["spacing_m"] = spacing_m

        return configuration


    def execute(self, inputs):

        try:

            configuration = self.validate_inputs(inputs)

        except ValueError as error:

            return {
                "success": False,
                "stage": "validation",
                "message": str(error)
            }

        vehicle_count = configuration.get(
            "vehicle_count", 1
        )

        spacing_m = configuration.get(
            "spacing_m", 3.0
        )

        try:

            if vehicle_count == 1:

                result = self.coordinator.start(
                    world_name=configuration["world_name"],
                    headless=configuration["headless"],
                    readiness_timeout=configuration[
                        "readiness_timeout"
                    ]
                )

            else:

                result = self.coordinator.start_swarm(
                    world_name=configuration["world_name"],
                    vehicle_count=vehicle_count,
                    spacing_m=spacing_m,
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
        sample_interval=1.0,
        expected_count=1,
        expected_spacing=3.0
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

            self.validate_inputs({
                "world_name": expected_world,
                "vehicle_count": expected_count,
                "spacing_m": expected_spacing
            })

            if expected_count == 1:

                result = self.coordinator.verify_simulation(
                    expected_world=expected_world,
                    expected_vehicle="x500_0",
                    expected_count=1,
                    model_type="x500",
                    required_topics=required_topics,
                    required_sensors=required_sensors,
                    sample_interval=sample_interval
                )

            else:

                result = self.coordinator.verify_swarm(
                    expected_world=expected_world,
                    expected_count=expected_count,
                    expected_spacing=expected_spacing,
                    required_sensors=required_sensors,
                    sample_interval=sample_interval
                )

                if required_topics is not None:

                    topic_check = (
                        self.coordinator.runtime_verifier
                        .verify_required_topics(required_topics)
                    )

                    result["checks"]["gazebo_topics"] = (
                        topic_check
                    )

                    if not topic_check["success"]:

                        result["success"] = False

                        result["failed_checks"].append(
                            "gazebo_topics"
                        )

                        result["message"] = (
                            "Swarm verification failed."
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

        if self.coordinator.vehicle_count > 1:

            return self.coordinator.get_swarm_status()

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

    