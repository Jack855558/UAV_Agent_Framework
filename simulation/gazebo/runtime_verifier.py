import subprocess
import time


class GazeboRuntimeVerifier:

    def __init__(self, command_timeout=5):

        self.command_timeout = command_timeout

    def get_services(self):

        result = subprocess.run(
            ["gz", "service", "-l"],
            capture_output=True,
            text=True,
            timeout=self.command_timeout,
            check=True
        )

        services = [
            line.strip()
            for line in result.stdout.splitlines()
            if line.strip().startswith("/")
        ]

        return services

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