
import time
import json
import subprocess

from simulation.coordinator import SimulationCoordinator


def inspect_models(coordinator):

    result = subprocess.run(
        ["gz", "model", "--list"],
        env=coordinator.gazebo_manager.build_environment(),
        capture_output=True,
        text=True,
        timeout=10,
        check=True
    )

    return result.stdout


def run_experiment(coordinator, world_name):

    start_time = time.monotonic()

    result = {
        "world_name": world_name,
        "success": False,
        "startup_success": False,
        "vehicle_found": False,
        "cleanup_success": False,
        "error": None,
        "cleanup_error": None
    }

    try:

        print(f"\nStarting experiment: {world_name}")

        startup = coordinator.start(
            world_name=world_name,
            headless=True
        )

        result["startup_success"] = startup["success"]

        result["partition"] = startup["partition"]

        result["gazebo_pid"] = startup["gazebo_pid"]

        result["px4_pid"] = startup["px4_pid"]

        print("Waiting for PX4 initialization...")

        for _ in range(20):

            if not coordinator.is_running():

                raise RuntimeError(
                    "Simulator terminated unexpectedly."
                )

            time.sleep(1)

        models = inspect_models(coordinator)

        print("\nGazebo models:")
        print(models)

        result["vehicle_found"] = (
            "x500_0" in models.split()
        )

        if not result["vehicle_found"]:

            raise RuntimeError(
                "Expected X500 vehicle not found."
            )

        if not coordinator.is_running():

            raise RuntimeError(
                "Simulator terminated during inspection."
            )

    except Exception as error:

        result["error"] = str(error)

    finally:

        print("\nStopping simulation...")

        try:

            coordinator.stop()

            result["cleanup_success"] = (
                coordinator.gazebo_manager.process is None
                and coordinator.px4_manager.process is None
                and not coordinator.gazebo_manager.is_running()
                and not coordinator.px4_manager.is_running()
            )

        except Exception as error:

            result["cleanup_error"] = str(error)

    result["success"] = (
        result["startup_success"]
        and result["vehicle_found"]
        and result["cleanup_success"]
        and result["error"] is None
        and result["cleanup_error"] is None
    )

    result["duration_seconds"] = round(
        time.monotonic() - start_time,
        2
    )

    return result


def main():

    world_names = [
        "research_lab",
        "security_lab",
        "swarm_lab"
    ]

    coordinator = SimulationCoordinator()

    results = []

    for world_name in world_names:

        result = run_experiment(
            coordinator,
            world_name
        )

        results.append(result)

        print("\nExperiment result:")

        print(json.dumps(result, indent=4))

        if not result["cleanup_success"]:

            print(
                "\nCleanup failed. "
                "Remaining experiments cancelled."
            )

            break

        time.sleep(2)

    successful = sum(
        result["success"]
        for result in results
    )

    summary = {
        "requested_experiments": len(world_names),
        "completed_experiments": len(results),
        "successful_experiments": successful,
        "failed_experiments": len(results) - successful,
        "results": results
    }

    print("\n" + "=" * 50)

    print("REPEATED SIMULATION SUMMARY")

    print("=" * 50)

    print(json.dumps(summary, indent=4))


if __name__ == "__main__":

    main()
