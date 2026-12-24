
import json
import time

from datetime import datetime, timezone
from pathlib import Path

from simulation.coordinator import SimulationCoordinator
from simulation.px4.process_manager import PX4ProcessManager
from simulation.px4.runtime_verifier import PX4RuntimeVerifier


WORLD_NAME = "multi_uav_lab"
VEHICLE_COUNT = 3
SPACING_M = 3.0


def save_results(results):

    directory = Path("experiments/results")

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    path = directory / (
        f"multi_uav_live_{timestamp}.json"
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

    return path


def main():

    coordinator = SimulationCoordinator()

    managers = []

    results = {
        "experiment": "multi_uav_live_deployment",
        "world_name": WORLD_NAME,
        "expected_count": VEHICLE_COUNT,
        "requested_spacing_m": SPACING_M,
        "vehicles": {},
        "checks": {},
        "success": False,
        "cleanup_success": False,
        "cleanup_errors": [],
        "error": None
    }

    start_time = time.monotonic()

    try:

        print("\nPreparing shared Gazebo world...")

        world_file = coordinator.world_builder.save_world(
            WORLD_NAME
        )

        gazebo_pid = coordinator.gazebo_manager.start(
            world_file,
            headless=False
        )

        results["gazebo_pid"] = gazebo_pid

        partition = coordinator.gazebo_manager.partition

        readiness = (
            coordinator.runtime_verifier.wait_for_px4_readiness(
                WORLD_NAME,
                timeout=60
            )
        )

        results["checks"]["gazebo_readiness"] = readiness

        if not readiness["success"]:
            raise RuntimeError(readiness["message"])

        for instance_id in range(VEHICLE_COUNT):

            vehicle_name = f"x500_{instance_id}"

            position = (
                instance_id * SPACING_M,
                0,
                0
            )

            print(f"\nLaunching {vehicle_name}")
            print("Requested position:", position)

            manager = PX4ProcessManager(
                px4_directory=(
                    coordinator.environment_loader.px4_directory
                ),
                environment_loader=(
                    coordinator.environment_loader
                ),
                instance_id=instance_id,
                spawn_position=position
            )

            managers.append(manager)

            pid = manager.start_standalone(
                world_name=WORLD_NAME,
                partition=partition
            )

            results["vehicles"][vehicle_name] = {
                "instance_id": instance_id,
                "pid": pid,
                "requested_position": position
            }

            deadline = time.monotonic() + 60

            while True:

                if not coordinator.gazebo_manager.is_running():
                    raise RuntimeError(
                        "Gazebo terminated during deployment."
                    )

                if not all(
                    item.is_running()
                    for item in managers
                ):
                    raise RuntimeError(
                        "A PX4 instance terminated during deployment."
                    )

                identity = (
                    coordinator.runtime_verifier.verify_vehicle_identity(
                        vehicle_name
                    )
                )

                if identity["success"]:
                    break

                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        f"{vehicle_name} did not spawn."
                    )

                time.sleep(1)

            print(f"{vehicle_name} detected in Gazebo.")

        print("\nWaiting for sensor initialization...")

        deadline = time.monotonic() + 20

        while time.monotonic() < deadline:

            if not coordinator.gazebo_manager.is_running():
                raise RuntimeError("Gazebo terminated.")

            if not all(
                manager.is_running()
                for manager in managers
            ):
                raise RuntimeError("A PX4 instance terminated.")

            time.sleep(1)

        results["checks"]["world"] = (
            coordinator.runtime_verifier.verify_world(
                WORLD_NAME
            )
        )

        results["checks"]["vehicle_count"] = (
            coordinator.runtime_verifier.verify_vehicle_count(
                VEHICLE_COUNT
            )
        )

        for manager in managers:

            vehicle_name = f"x500_{manager.instance_id}"

            print(f"\nVerifying {vehicle_name}...")

            verifier = PX4RuntimeVerifier(
                process_manager=manager
            )

            identity = (
                coordinator.runtime_verifier.verify_vehicle_identity(
                    vehicle_name
                )
            )

            sensors = verifier.verify_required_sensors()

            process_status = manager.get_status()

            vehicle_result = results["vehicles"][vehicle_name]

            vehicle_result.update({
                "identity": identity,
                "sensors": sensors,
                "process_status": process_status,
                "success": (
                    identity["success"]
                    and sensors["success"]
                    and process_status["running"]
                )
            })

            print("Identity:", identity["success"])
            print("Sensors:", sensors["success"])
            print("Process:", process_status["running"])

        results["checks"]["final_processes"] = {
            "success": (
                coordinator.gazebo_manager.is_running()
                and all(
                    manager.is_running()
                    for manager in managers
                )
            )
        }

        pids = [
            manager.process.pid
            for manager in managers
        ]

        results["checks"]["independent_processes"] = {
            "success": (
                len(pids) == VEHICLE_COUNT
                and len(set(pids)) == VEHICLE_COUNT
            ),
            "pids": pids
        }

        results["success"] = (
            len(results["vehicles"]) == VEHICLE_COUNT
            and all(
                check["success"]
                for check in results["checks"].values()
            )
            and all(
                vehicle["success"]
                for vehicle in results["vehicles"].values()
            )
        )

        print("\nMULTI-UAV VERIFICATION")

        for name, check in results["checks"].items():
            print(name, ":", check["success"])

        print("\nDeployment success:", results["success"])

        if results["success"]:

            input(
                "\nInspect the three UAVs in Gazebo. "
                "Press Enter to stop..."
            )

    except KeyboardInterrupt:

        results["success"] = False
        results["error"] = "Experiment interrupted."

    except Exception as error:

        results["success"] = False
        results["error"] = str(error)

        print("\nExperiment error:", error)

    finally:

        print("\nCleaning up simulation...")

        for manager in reversed(managers):

            try:
                manager.stop()

            except Exception as error:

                results["cleanup_errors"].append(
                    f"PX4 {manager.instance_id}: {error}"
                )

        try:
            coordinator.gazebo_manager.stop()

        except Exception as error:

            results["cleanup_errors"].append(
                f"Gazebo: {error}"
            )

        results["cleanup_success"] = (
            not results["cleanup_errors"]
            and not coordinator.gazebo_manager.is_running()
            and all(
                not manager.is_running()
                and not manager.is_process_group_running()
                for manager in managers
            )
        )

        results["success"] = (
            results["success"]
            and results["cleanup_success"]
        )

        results["duration_seconds"] = (
            time.monotonic() - start_time
        )

        path = save_results(results)

        print("Cleanup successful:", results["cleanup_success"])
        print("Overall success:", results["success"])
        print("Results saved:", path)

    return 0 if results["success"] else 1


if __name__ == "__main__":

    raise SystemExit(main())
