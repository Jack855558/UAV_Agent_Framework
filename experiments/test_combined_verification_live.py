
import json
import time

from pathlib import Path
from datetime import datetime, timezone

from simulation.coordinator import SimulationCoordinator


def evaluate_experiment(
    name,
    expected_success,
    expected_failed_checks,
    verification
):

    actual_success = verification["success"]

    actual_failed_checks = verification["failed_checks"]

    outcome_correct = (
        actual_success == expected_success
    )

    evidence_correct = (
        set(actual_failed_checks)
        == set(expected_failed_checks)
    )

    return {
        "experiment": name,
        "expected_success": expected_success,
        "actual_success": actual_success,
        "expected_failed_checks": expected_failed_checks,
        "actual_failed_checks": actual_failed_checks,
        "outcome_correct": outcome_correct,
        "evidence_correct": evidence_correct,
        "passed": outcome_correct and evidence_correct,
        "verification": verification
    }


def save_results(summary):

    results_directory = Path("experiments/results")

    results_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    results_file = results_directory / (
        f"combined_verification_{timestamp}.json"
    )

    with results_file.open("w") as file:

        json.dump(summary, file, indent=4)

    return results_file


def main():

    coordinator = SimulationCoordinator()

    results = []
    errors = []

    requested_experiments = 7

    cleanup_success = False

    start_time = time.monotonic()

    try:

        print("Starting combined simulation...")

        coordinator.start(
            world_name="security_lab",
            headless=True
        )

        print("Waiting for initialization...")

        for _ in range(20):

            if not coordinator.is_running():

                raise RuntimeError(
                    "Simulation terminated during initialization."
                )

            time.sleep(1)

        # Experiment 1: Healthy simulation

        print("\nExperiment 1: Healthy simulation")

        verification = coordinator.verify_simulation(
            expected_world="security_lab",
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="healthy_simulation",
                expected_success=True,
                expected_failed_checks=[],
                verification=verification
            )
        )

        # Experiment 2: Incorrect world

        print("\nExperiment 2: Incorrect world")

        verification = coordinator.verify_simulation(
            expected_world="incorrect_world",
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="incorrect_world",
                expected_success=False,
                expected_failed_checks=["world"],
                verification=verification
            )
        )

        # Experiment 3: Incorrect vehicle identity

        print("\nExperiment 3: Incorrect vehicle identity")

        verification = coordinator.verify_simulation(
            expected_world="security_lab",
            expected_vehicle="x500_99",
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="incorrect_vehicle_identity",
                expected_success=False,
                expected_failed_checks=["vehicle_identity"],
                verification=verification
            )
        )

        # Experiment 4: Incorrect vehicle count

        print("\nExperiment 4: Incorrect vehicle count")

        verification = coordinator.verify_simulation(
            expected_world="security_lab",
            expected_count=3,
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="incorrect_vehicle_count",
                expected_success=False,
                expected_failed_checks=["vehicle_count"],
                verification=verification
            )
        )

        # Experiment 5: Missing Gazebo topic

        print("\nExperiment 5: Missing Gazebo topic")

        verification = coordinator.verify_simulation(
            expected_world="security_lab",
            required_topics=[
                "/nonexistent_test_topic"
            ],
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="missing_gazebo_topic",
                expected_success=False,
                expected_failed_checks=["gazebo_topics"],
                verification=verification
            )
        )

        # Experiment 6: Missing PX4 sensor

        print("\nExperiment 6: Missing PX4 sensor")

        verification = coordinator.verify_simulation(
            expected_world="security_lab",
            required_sensors=[
                "sensor_accel",
                "sensor_gyro",
                "nonexistent_test_sensor"
            ],
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="missing_px4_sensor",
                expected_success=False,
                expected_failed_checks=["px4_sensors"],
                verification=verification
            )
        )

        # Stop simulation before final experiment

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
                "Simulation cleanup unsuccessful."
            )

        # Experiment 7: Stopped simulation

        print("\nExperiment 7: Stopped simulation")

        verification = coordinator.verify_simulation(
            expected_world="security_lab",
            sample_interval=2.0
        )

        results.append(
            evaluate_experiment(
                name="stopped_simulation",
                expected_success=False,
                expected_failed_checks=["initial_processes"],
                verification=verification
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
                f"Cleanup failed: {error}"
            )

    completed_experiments = len(results)

    passed_experiments = sum(
        result["passed"]
        for result in results
    )

    failed_experiments = (
        completed_experiments - passed_experiments
    )

    incomplete_experiments = (
        requested_experiments - completed_experiments
    )

    duration = time.monotonic() - start_time

    summary = {
        "requested_experiments": requested_experiments,
        "completed_experiments": completed_experiments,
        "passed_experiments": passed_experiments,
        "failed_experiments": failed_experiments,
        "incomplete_experiments": incomplete_experiments,
        "cleanup_success": cleanup_success,
        "errors": errors,
        "duration_seconds": duration,
        "success": (
            passed_experiments == requested_experiments
            and cleanup_success
            and not errors
        ),
        "results": results
    }

    results_file = save_results(summary)

    print("\n" + "=" * 60)
    print("COMBINED VERIFICATION RESULTS")
    print("=" * 60)

    for result in results:

        status = (
            "PASS"
            if result["passed"]
            else "FAIL"
        )

        print(f"\n{result['experiment']}: {status}")

        print(
            "  Expected success:",
            result["expected_success"]
        )

        print(
            "  Actual success:",
            result["actual_success"]
        )

        print(
            "  Expected failed checks:",
            result["expected_failed_checks"]
        )

        print(
            "  Actual failed checks:",
            result["actual_failed_checks"]
        )

        print(
            "  Evidence correct:",
            result["evidence_correct"]
        )

    print("\n" + "=" * 60)

    print("Requested:", requested_experiments)
    print("Completed:", completed_experiments)
    print("Passed:", passed_experiments)
    print("Failed:", failed_experiments)
    print("Incomplete:", incomplete_experiments)
    print("Cleanup successful:", cleanup_success)
    print("Errors:", errors)
    print("Duration:", round(duration, 2), "seconds")
    print("Overall success:", summary["success"])
    print("Results saved:", results_file)

    return summary


if __name__ == "__main__":

    summary = main()

    raise SystemExit(
        0 if summary["success"] else 1
    )
