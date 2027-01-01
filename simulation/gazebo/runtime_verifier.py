import os
import subprocess
import time
import re
import math

class GazeboRuntimeVerifier:

    def __init__(
        self,
        command_timeout=5,
        partition=None
    ):

        self.command_timeout = command_timeout

        self.partition = partition

    
    def get_services(self):

        environment = os.environ.copy()

        if self.partition is not None:

            environment["GZ_PARTITION"] = self.partition

        result = subprocess.run(
            ["gz", "service", "-l"],
            capture_output=True,
            text=True,
            timeout=self.command_timeout,
            check=True,
            env=environment
        )

        services = [
            line.strip()
            for line in result.stdout.splitlines()
            if line.strip().startswith("/")
        ]

        return services


    def get_topics(self):

        environment = os.environ.copy()

        if self.partition is not None:

            environment["GZ_PARTITION"] = self.partition

        result = subprocess.run(
            ["gz", "topic", "-l"],
            capture_output=True,
            text=True,
            timeout=self.command_timeout,
            check=True,
            env=environment
        )

        return list(dict.fromkeys(
            line.strip()
            for line in result.stdout.splitlines()
            if line.strip().startswith("/")
        ))


    def get_vehicle_topics(
        self,
        vehicle_name,
        world_name=None
    ):

        if (
            not isinstance(vehicle_name, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_]+",
                vehicle_name
            )
        ):

            raise ValueError(
                "Invalid vehicle name."
            )

        if world_name is not None:

            if (
                not isinstance(world_name, str)
                or not re.fullmatch(
                    r"[A-Za-z0-9_]+",
                    world_name
                )
            ):

                raise ValueError(
                    "Invalid world name."
                )

        topics = self.get_topics()

        model_prefix = f"/model/{vehicle_name}/"

        if world_name is None:

            world_pattern = (
                rf"/world/[^/]+/model/"
                rf"{re.escape(vehicle_name)}/"
            )

        else:

            world_pattern = (
                rf"/world/{re.escape(world_name)}/model/"
                rf"{re.escape(vehicle_name)}/"
            )

        return [
            topic
            for topic in topics
            if (
                topic.startswith(model_prefix)
                or re.match(world_pattern, topic)
            )
        ]

    
    def verify_required_topics(
        self,
        required_topics
    ):

        if (
            not isinstance(required_topics, (list, tuple))
            or not required_topics
        ):

            raise ValueError(
                "Required topics must be a non-empty list or tuple."
            )

        for topic in required_topics:

            if (
                not isinstance(topic, str)
                or not topic.startswith("/")
                or topic == "/"
                or any(
                    character.isspace()
                    for character in topic
                )
            ):

                raise ValueError(
                    "Invalid required topic."
                )

        required_topics = list(
            dict.fromkeys(required_topics)
        )

        try:

            available_topics = self.get_topics()

        except (subprocess.SubprocessError, OSError) as error:

            return {
                "success": False,
                "required_topics": required_topics,
                "available_topics": None,
                "missing_topics": None,
                "message": (
                    f"Gazebo topic query failed: {error}"
                )
            }

        missing_topics = [
            topic
            for topic in required_topics
            if topic not in available_topics
        ]

        success = not missing_topics

        return {
            "success": success,
            "required_topics": required_topics,
            "available_topics": available_topics,
            "missing_topics": missing_topics,
            "message": (
                "Required topics verified."
                if success
                else "Required topics missing."
            )
        }

    def parse_model_output(self, output):

        models = []

        for line in output.splitlines():

            line = line.strip()

            if not line.startswith("- "):

                continue

            model_name = line[2:].strip()

            if model_name and model_name not in models:

                models.append(model_name)

        return models


    def get_models(self):

        environment = os.environ.copy()

        if self.partition is not None:

            environment["GZ_PARTITION"] = self.partition

        result = subprocess.run(
            ["gz", "model", "--list"],
            capture_output=True,
            text=True,
            timeout=self.command_timeout,
            check=True,
            env=environment
        )

        return self.parse_model_output(
            result.stdout
        )


    def get_vehicle_models(self, model_type="x500"):

        if (
            not isinstance(model_type, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_]+",
                model_type
            )
        ):

            raise ValueError(
                "Invalid vehicle model type."
            )

        models = self.get_models()

        pattern = (
            rf"{re.escape(model_type)}_[0-9]+"
        )

        return [
            model
            for model in models
            if re.fullmatch(pattern, model)
        ]

    
    def verify_vehicle_identity(self, expected_name):

        if (
            not isinstance(expected_name, str)
            or not expected_name.strip()
        ):

            raise ValueError(
                "Expected vehicle name is required."
            )

        try:

            models = self.get_models()

        except (subprocess.SubprocessError, OSError) as error:

            return {
                "success": False,
                "expected": expected_name,
                "actual": None,
                "available_models": None,
                "message": (
                    f"Gazebo model query failed: {error}"
                )
            }

        found = expected_name in models

        return {
            "success": found,
            "expected": expected_name,
            "actual": expected_name if found else None,
            "available_models": models,
            "message": (
                "Vehicle identity verified."
                if found
                else "Expected vehicle not found."
            )
        }

    
    def verify_vehicle_count(
        self,
        expected_count,
        model_type="x500"
    ):

        if (
            type(expected_count) is not int
            or expected_count < 0
        ):

            raise ValueError(
                "Expected vehicle count must be "
                "a non-negative integer."
            )

        try:

            vehicles = self.get_vehicle_models(
                model_type=model_type
            )

        except (subprocess.SubprocessError, OSError) as error:

            return {
                "success": False,
                "expected": expected_count,
                "actual": None,
                "model_type": model_type,
                "vehicles": None,
                "message": (
                    f"Gazebo model query failed: {error}"
                )
            }

        actual_count = len(vehicles)

        success = actual_count == expected_count

        return {
            "success": success,
            "expected": expected_count,
            "actual": actual_count,
            "model_type": model_type,
            "vehicles": vehicles,
            "message": (
                "Vehicle count verified."
                if success
                else "Vehicle count mismatch."
            )
        }

    def verify_world(self, expected_world):

        expected_service = (
            f"/world/{expected_world}/control"
        )

        try:

            services = self.get_services()

        except (
            subprocess.SubprocessError,
            OSError
        ) as error:

            return {
                "success": False,
                "expected": expected_world,
                "actual": None,
                "message": (
                    f"Gazebo service query failed: {error}"
                )
            }

        success = expected_service in services

        return {
            "success": success,
            "expected": expected_world,
            "actual": expected_world if success else None,
            "message": (
                "Gazebo world control service verified."
                if success
                else "Expected Gazebo world service not found."
            )
        }

    
    def get_required_px4_services(
        self,
        world_name
    ):

        return [
            f"/world/{world_name}/control",
            f"/world/{world_name}/create",
            f"/world/{world_name}/scene/info"
        ]

    
    def verify_px4_readiness(
        self,
        world_name
    ):

        required_services = (
            self.get_required_px4_services(
                world_name
            )
        )

        try:

            available_services = self.get_services()

        except (
            subprocess.SubprocessError,
            OSError
        ) as error:

            return {
                "success": False,
                "world_name": world_name,
                "required_services": required_services,
                "available_services": [],
                "missing_services": required_services,
                "message": (
                    f"Gazebo service query failed: {error}"
                )
            }

        missing_services = [
            service
            for service in required_services
            if service not in available_services
        ]

        success = not missing_services

        return {
            "success": success,
            "world_name": world_name,
            "required_services": required_services,
            "available_services": available_services,
            "missing_services": missing_services,
            "message": (
                "Required PX4 world services verified."
                if success
                else "Required PX4 world services missing."
            )
        }

    
    def wait_for_px4_readiness(
        self,
        world_name,
        timeout=30,
        poll_interval=1
    ):

        if timeout <= 0:

            raise ValueError(
                "Timeout must be positive."
            )

        if poll_interval <= 0:

            raise ValueError(
                "Poll interval must be positive."
            )

        deadline = time.monotonic() + timeout

        while True:

            result = self.verify_px4_readiness(
                world_name
            )

            if result["success"]:

                return result

            remaining = (
                deadline - time.monotonic()
            )

            if remaining <= 0:

                return {
                    **result,
                    "message": (
                        "Timed out waiting for PX4 readiness. "
                        + result["message"]
                    )
                }

            time.sleep(
                min(poll_interval, remaining)
            )

    def wait_for_world(
        self,
        expected_world,
        timeout=30,
        poll_interval=1
    ):

        deadline = time.monotonic() + timeout

        while True:

            result = self.verify_world(expected_world)

            if result["success"]:

                return result

            remaining = deadline - time.monotonic()

            if remaining <= 0:

                return {
                    **result,
                    "message": (
                        "Timed out waiting for Gazebo world. "
                        + result["message"]
                    )
                }

            time.sleep(
                min(poll_interval, remaining)
            )

    
    def parse_model_position(self, output, expected_name):

        pattern = (
            r"Model:\s*\[\d+\]\s*"
            r"- Name:\s*(\S+)\s*"
            r"- Pose \[ XYZ \(m\) \] \[ RPY \(rad\) \]:\s*"
            r"\[([^\]]+)\]"
        )

        match = re.search(pattern, output)

        if match is None:
            raise ValueError("Model position not found.")

        if match.group(1) != expected_name:
            raise ValueError("Unexpected model identity.")

        coordinates = tuple(
            float(value)
            for value in match.group(2).split()
        )

        if (
            len(coordinates) != 3
            or not all(
                math.isfinite(value)
                for value in coordinates
            )
        ):
            raise ValueError("Invalid model coordinates.")

        return {
            "x": coordinates[0],
            "y": coordinates[1],
            "z": coordinates[2]
        }


    def get_model_position(self, vehicle_name):

        if (
            not isinstance(vehicle_name, str)
            or not re.fullmatch(
                r"[A-Za-z0-9_]+",
                vehicle_name
            )
        ):
            raise ValueError("Invalid vehicle name.")

        environment = os.environ.copy()

        if self.partition is not None:
            environment["GZ_PARTITION"] = self.partition

        result = subprocess.run(
            [
                "gz",
                "model",
                "-m",
                vehicle_name,
                "--pose"
            ],
            capture_output=True,
            text=True,
            timeout=self.command_timeout,
            check=True,
            env=environment
        )

        return self.parse_model_position(
            result.stdout,
            vehicle_name
        )

    def get_model_position_with_retry(
        self,
        vehicle_name,
        attempts=3,
        retry_delay=0.5,
        observation_errors=None
    ):

        if type(attempts) is not int or attempts < 1:

            raise ValueError(
                "Attempts must be a positive integer."
            )

        if (
            isinstance(retry_delay, bool)
            or not isinstance(retry_delay, (int, float))
            or not math.isfinite(retry_delay)
            or retry_delay < 0
        ):

            raise ValueError("Invalid retry delay.")

        if observation_errors is None:

            observation_errors = []

        for attempt in range(1, attempts + 1):

            try:

                return self.get_model_position(
                    vehicle_name
                )

            except (
                ValueError,
                subprocess.TimeoutExpired
            ) as error:

                recoverable = (
                    isinstance(
                        error,
                        subprocess.TimeoutExpired
                    )
                    or str(error) == "Model position not found."
                )

                observation_errors.append({
                    "vehicle_name": vehicle_name,
                    "attempt": attempt,
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "recoverable": recoverable
                })

                if not recoverable or attempt == attempts:

                    raise

                time.sleep(retry_delay)

    def verify_vehicle_spacing(
        self,
        vehicle_names,
        expected_spacing,
        tolerance=0.1
    ):

        if (
            not isinstance(vehicle_names, (list, tuple))
            or not vehicle_names
            or any(
                not isinstance(name, str)
                or not name.strip()
                for name in vehicle_names
            )
            or len(set(vehicle_names)) != len(vehicle_names)
        ):
            raise ValueError("Invalid vehicle names.")

        for value in (expected_spacing, tolerance):

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value <= 0
            ):
                raise ValueError(
                    "Spacing and tolerance must be positive."
                )

        positions = {}
        measurements = []
        observation_errors = []

        try:

            for name in vehicle_names:

                positions[name] = (
                    self.get_model_position_with_retry(
                        name,
                        observation_errors=observation_errors
                    )
                )

        except (
            ValueError,
            OSError,
            subprocess.SubprocessError
        ) as error:

            return {
                "success": False,
                "positions": positions,
                "measurements": measurements,
                "message": str(error), 
                "observation_errors": observation_errors,
                "observation_error_count": len(observation_errors),
            }

        for i, first in enumerate(vehicle_names):

            for j in range(i + 1, len(vehicle_names)):

                second = vehicle_names[j]

                a = positions[first]
                b = positions[second]

                actual = math.hypot(
                    b["x"] - a["x"],
                    b["y"] - a["y"]
                )

                expected = (j - i) * expected_spacing

                error = abs(actual - expected)

                measurements.append({
                    "first": first,
                    "second": second,
                    "expected_m": expected,
                    "actual_m": actual,
                    "error_m": error,
                    "success": error <= tolerance
                })

        success = all(
            item["success"]
            for item in measurements
        )

        return {
            "success": success,
            "expected_spacing_m": expected_spacing,
            "tolerance_m": tolerance,
            "positions": positions,
            "measurements": measurements,
            "message": (
                "Vehicle spacing verified."
                if success
                else "Vehicle spacing mismatch."
            ), 
            "observation_errors": observation_errors,
            "observation_error_count": len(observation_errors),
        }
