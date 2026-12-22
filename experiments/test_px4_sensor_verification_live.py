
import json
import time

from pathlib import Path
from datetime import datetime, timezone

from simulation.coordinator import SimulationCoordinator
from simulation.px4.runtime_verifier import PX4RuntimeVerifier


def evaluate_experiment(
    name,
    expected_success,
    verification,
    evidence_correct=True
):

    actual_success = verification["success"]

    passed = (
        actual_success is expected_success
        and evidence_correct
    )

    return {
        "experiment": name,
        "expected_success": expected_success,
        "actual_success": actual_success,
        "evidence_correct": evidence_correct,
        "passed": passed,
        "verification": verification
    }


def save_results(results):

    output_directory = Path(
        "experiments/results"
    )

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    output_file = (
        output_directory
        / f"px4_sensor_verification_{timestamp}.json"
    )

    with output_file.open("w") as file:

        json.dump(
            results,
            file,
            indent=4
        )

    return output_file


def main():

    coordinator = SimulationCoordinator()

    verifier = PX4RuntimeVerifier(
        process_manager=coordinator.px4_manager
    )

    results = []
    errors = []

    cleanup_success = False

    start_time = time.monotonic()

    try:

        coordinator.start(
            world_name="security_lab",
            headless=True
        )

        print("\nWaiting for PX4 initialization...")

        for _ in range(20):

            if not coordinator.is_running():

                raise RuntimeError(
                    "Simulator terminated unexpectedly."
                )

            time.sleep(1)

        # Experiment 1: Healthy simulation

        print("\nExperiment 1: Healthy simulation")

        verification = verifier.verify_required_sensors(
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="healthy_simulation",
                expected_success=True,
                verification=verification,
                evidence_correct=(
                    verification["successful_count"] == 6
                    and verification["failed_count"] == 0
                )
            )
        )

        # Experiment 2: Nonexistent sensor

        print("\nExperiment 2: Nonexistent sensor")

        verification = verifier.verify_sensor_freshness(
            sensor_name="nonexistent_test_sensor",
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="nonexistent_sensor",
                expected_success=False,
                verification=verification,
                evidence_correct=(
                    verification["first_sample"] is not None
                    and not verification["first_sample"]["success"]
                    and verification["second_sample"] is None
                )
            )
        )

        # Experiment 3: Mixed sensor requirements

        print("\nExperiment 3: Mixed sensor requirements")

        verification = verifier.verify_required_sensors(
            required_sensors=[
                "sensor_accel",
                "sensor_gyro",
                "nonexistent_test_sensor"
            ],
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="mixed_sensor_requirements",
                expected_success=False,
                verification=verification,
                evidence_correct=(
                    verification["successful_count"] == 2
                    and verification["failed_count"] == 1
                    and verification["failed_sensors"] == [
                        "nonexistent_test_sensor"
                    ]
                )
            )
        )

        if not coordinator.is_running():

            raise RuntimeError(
                "Simulator terminated during experiments."
            )

        # Stop the simulation before Experiment 4

        print("\nStopping simulation...")

        coordinator.stop()

        cleanup_success = (
            coordinator.gazebo_manager.process is None
            and coordinator.px4_manager.process is None
            and not coordinator.gazebo_manager.is_running()
            and not coordinator.px4_manager.is_running()
        )

        if not cleanup_success:

            raise RuntimeError(
                "Simulation cleanup failed."
            )

        # Experiment 4: Stopped simulation

        print("\nExperiment 4: Stopped simulation")

        verification = verifier.verify_sensor_freshness(
            sensor_name="sensor_combined",
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="stopped_simulation",
                expected_success=False,
                verification=verification,
                evidence_correct=(
                    verification["timestamp_increasing"] is None
                    and verification["second_sample"] is None
                )
            )
        )

    except Exception as error:

        errors.append(str(error))

    finally:

        try:

            coordinator.stop()

            cleanup_success = (
                coordinator.gazebo_manager.process is None
                and coordinator.px4_manager.process is None
                and not coordinator.gazebo_manager.is_running()
                and not coordinator.px4_manager.is_running()
            )

        except Exception as error:

            cleanup_success = False

            errors.append(
                f"Cleanup error: {error}"
            )

    passed_count = sum(
        result["passed"]
        for result in results
    )

    summary = {
        "requested_experiments": 4,
        "completed_experiments": len(results),
        "passed_experiments": passed_count,
        "failed_experiments": (
            len(results) - passed_count
        ),
        "incomplete_experiments": (
            4 - len(results)
        ),
        "cleanup_success": cleanup_success,
        "errors": errors,
        "duration_seconds": round(
            time.monotonic() - start_time,
            2
        ),
        "success": (
            len(results) == 4
            and passed_count == 4
            and cleanup_success
            and not errors
        ),
        "results": results
    }

    output_file = save_results(summary)

    print("\n" + "=" * 60)
    print("PX4 SENSOR VERIFICATION EXPERIMENTS")
    print("=" * 60)

    for result in results:

        status = (
            "PASS"
            if result["passed"]
            else "FAIL"
        )

        print(
            f"{result['experiment']}: {status}"
        )

        print(
            f"  Expected: {result['expected_success']}"
        )

        print(
            f"  Actual:   {result['actual_success']}"
        )

        print(
            f"  Evidence correct: "
            f"{result['evidence_correct']}"
        )

    print("\nCompleted:", len(results), "/ 4")
    print("Passed:", passed_count, "/ 4")
    print("Cleanup successful:", cleanup_success)
    print("Overall success:", summary["success"])
    print("Errors:", errors)
    print("Results saved to:", output_file)

    return summary


if __name__ == "__main__":

    summary = main()

    raise SystemExit(
        0 if summary["success"] else 1
    )
