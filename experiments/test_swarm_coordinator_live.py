
import json
import time

from pathlib import Path
from datetime import datetime, timezone

from simulation.coordinator import SimulationCoordinator


def main():

    coordinator = SimulationCoordinator()

    results = {
        "experiment": "swarm_coordinator_live",
        "success": False,
        "cleanup_success": False,
        "error": None
    }

    started = time.monotonic()

    try:

        results["startup"] = coordinator.start_swarm(
            world_name="coordinator_swarm_lab",
            vehicle_count=3,
            spacing_m=3.048,
            headless=False,
            readiness_timeout=60
        )

        print("\nWaiting for initialization...")

        deadline = time.monotonic() + 20

        while time.monotonic() < deadline:

            if not coordinator.is_running():

                raise RuntimeError(
                    "Swarm terminated during initialization."
                )

            time.sleep(1)

        print("\nVerifying correct configuration...")

        verification = coordinator.verify_swarm(
            expected_world="coordinator_swarm_lab",
            expected_count=3,
            expected_spacing=3.048
        )

        results["verification"] = verification

        for name, check in verification["checks"].items():

            print(name, ":", check["success"])

        print("\nMeasured positions:")

        print(json.dumps(
            verification["checks"].get("spacing", {}),
            indent=4
        ))

        print("\nTesting incorrect spacing requirement...")

        incorrect_spacing = coordinator.verify_swarm(
            expected_world="coordinator_swarm_lab",
            expected_count=3,
            expected_spacing=5,
            required_sensors=["sensor_accel"]
        )

        results["incorrect_spacing"] = incorrect_spacing

        print(
            "Incorrect spacing rejected:",
            not incorrect_spacing["success"]
        )

        print("\nTesting incorrect vehicle count...")

        incorrect_count = coordinator.verify_swarm(
            expected_world="coordinator_swarm_lab",
            expected_count=2,
            expected_spacing=3.048,
            required_sensors=["sensor_accel"]
        )

        results["incorrect_count"] = incorrect_count

        print(
            "Incorrect count rejected:",
            not incorrect_count["success"]
        )

        results["status"] = coordinator.get_swarm_status()

        results["success"] = (
            verification["success"]
            and not incorrect_spacing["success"]
            and "spacing" in incorrect_spacing["failed_checks"]
            and not incorrect_count["success"]
            and "vehicle_count" in incorrect_count["failed_checks"]
        )

        print("\nExperiment success:", results["success"])

        if results["success"]:

            input("\nPress Enter to stop the swarm...")

    except KeyboardInterrupt:

        results["error"] = "Experiment interrupted."
        results["success"] = False

    except Exception as error:

        results["error"] = str(error)
        results["success"] = False

        print("Experiment error:", error)

    finally:

        managers = coordinator.get_px4_managers()

        try:

            coordinator.stop()

            results["cleanup_success"] = (
                not coordinator.gazebo_manager.is_running()
                and all(
                    not manager.is_running()
                    and not manager.is_process_group_running()
                    for manager in managers
                )
            )

        except Exception as error:

            results["cleanup_error"] = str(error)

        results["success"] = (
            results["success"]
            and results["cleanup_success"]
        )

        results["duration_seconds"] = (
            time.monotonic() - started
        )

        directory = Path("experiments/results")

        directory.mkdir(
            parents=True,
            exist_ok=True
        )

        timestamp = datetime.now(
            timezone.utc
        ).strftime("%Y%m%d_%H%M%S_%f")

        path = directory / (
            f"swarm_coordinator_live_{timestamp}.json"
        )

        with path.open("w") as file:

            json.dump(
                results,
                file,
                indent=4,
                default=lambda value: (
                    value.decode(errors="replace")
                    if isinstance(value, bytes)
                    else str(value)
                )
            )

        print("\nCleanup success:", results["cleanup_success"])
        print("Overall success:", results["success"])
        print("Results saved:", path)

    return 0 if results["success"] else 1


if __name__ == "__main__":

    raise SystemExit(main())
