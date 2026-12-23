
import json
import time

from datetime import datetime, timezone
from pathlib import Path
from threading import Timer
from unittest.mock import patch

from agent.loop import AgentLoop


TASK = (
    "Create a headless UAV simulation "
    "called failure_lab."
)


EXPERIMENTS = [
    {
        "name": "startup_failure",
        "expected_stage": "startup",
        "verification_skipped": True
    },
    {
        "name": "initialization_failure",
        "expected_stage": "initialization",
        "verification_skipped": True
    },
    {
        "name": "verification_failure",
        "expected_stage": "initialization",
        "verification_skipped": False
    }
]


class ControlledLLMAdapter:

    def __init__(self):

        self.call_count = 0

    def generate(self, messages):

        self.call_count += 1

        return json.dumps({
            "actions": [
                {
                    "tool": "create_uav_simulation",
                    "inputs": {
                        "world_name": "failure_lab",
                        "headless": True,
                        "readiness_timeout": 30
                    }
                }
            ]
        })


def save_results(summary):

    directory = Path("experiments/results")

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    path = directory / (
        f"agent_uav_failure_live_{timestamp}.json"
    )

    with path.open("w") as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    return path


def execute_experiment(agent, experiment):

    tool = agent.uav_simulation_tool

    coordinator = tool.coordinator

    name = experiment["name"]

    if name == "startup_failure":

        # Introduce a PX4 startup error after
        # the coordinator has started Gazebo.

        with patch.object(
            coordinator.px4_manager,
            "start_standalone",
            side_effect=RuntimeError(
                "Controlled PX4 startup failure."
            )
        ):

            return agent.run(TASK)

    if name == "initialization_failure":

        original_initialize = (
            tool.wait_for_initialization
        )

        def initialize_with_failure():

            timer = Timer(
                5.0,
                coordinator.px4_manager.stop
            )

            timer.start()

            try:

                return original_initialize()

            finally:

                timer.cancel()

                timer.join()

        with patch.object(
            tool,
            "wait_for_initialization",
            side_effect=initialize_with_failure
        ):

            return agent.run(TASK)

    if name == "verification_failure":

        original_verify = tool.verify

        def verify_with_missing_sensor(
            expected_world
        ):

            return original_verify(
                expected_world=expected_world,
                required_sensors=[
                    "sensor_accel",
                    "sensor_gyro",
                    "nonexistent_test_sensor"
                ]
            )

        with patch.object(
            tool,
            "verify",
            side_effect=verify_with_missing_sensor
        ):

            return agent.run(TASK)

    raise ValueError(
        f"Unknown experiment: {name}"
    )


def evaluate_experiment(
    experiment,
    result,
    state,
    status,
    adapter
):

    observation = (
        result.get("observation") or {}
    )

    verification = (
        result.get("verification") or {}
    )

    history = result.get("history", [])

    checks = {
        "agent_rejected_task": (
            result["success"] is False
        ),
        "failed_status": (
            result["status"] == "failed"
        ),
        "single_iteration": (
            result["iterations"] == 1
        ),
        "correct_observation_stage": (
            observation.get("stage")
            == experiment["expected_stage"]
        ),
        "verification_failed": (
            verification.get("success") is False
        ),
        "verification_skip_correct": (
            verification.get("skipped", False)
            == experiment["verification_skipped"]
        ),
        "execution_history_recorded": (
            len(history) == 1
        ),
        "repair_budget_enforced": (
            len(history) == 1
            and history[0]["repair"]["status"]
            == "failed"
        ),
        "single_llm_call": (
            adapter.call_count == 1
        ),
        "internal_state_not_running": (
            state["running"] is False
        ),
        "gazebo_stopped": (
            status["gazebo"]["running"] is False
        ),
        "px4_stopped": (
            status["px4"]["running"] is False
        )
    }

    name = experiment["name"]

    if name == "startup_failure":

        checks["startup_failure_detected"] = (
            observation.get("success") is False
            and "Controlled PX4 startup failure"
            in observation.get("message", "")
        )

    elif name == "initialization_failure":

        checks["startup_success_preserved"] = (
            observation.get(
                "startup", {}
            ).get("success") is True
        )

        checks["initialization_failure_detected"] = (
            observation.get(
                "initialization", {}
            ).get("success") is False
        )

    elif name == "verification_failure":

        checks["startup_success_preserved"] = (
            observation.get(
                "startup", {}
            ).get("success") is True
        )

        checks["initialization_success_preserved"] = (
            observation.get(
                "initialization", {}
            ).get("success") is True
        )

        checks["sensor_failure_detected"] = (
            "px4_sensors"
            in verification.get("failed_checks", [])
        )

        sensor_evidence = (
            verification.get("checks", {})
            .get("px4_sensors", {})
        )

        checks["missing_sensor_identified"] = (
            "nonexistent_test_sensor"
            in sensor_evidence.get(
                "failed_sensors", []
            )
        )

    return checks


def run_experiment(experiment):

    adapter = ControlledLLMAdapter()

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_iterations=1,
        max_plan_repairs=0,
        enable_execution_repair=False
    )

    results = {
        "name": experiment["name"],
        "success": False,
        "agent_result": None,
        "simulation_state": None,
        "simulation_status": None,
        "checks": {},
        "error": None,
        "cleanup_error": None
    }

    start_time = time.monotonic()

    try:

        result = execute_experiment(
            agent,
            experiment
        )

        state = agent.simulation_state.get_state()

        status = agent.refresh_simulation_status()

        results["agent_result"] = result

        results["simulation_state"] = state

        results["simulation_status"] = status

        checks = evaluate_experiment(
            experiment,
            result,
            state,
            status,
            adapter
        )

        results["checks"] = checks

        results["success"] = all(
            checks.values()
        )

    except Exception as error:

        results["error"] = str(error)

        results["success"] = False

    finally:

        try:

            agent.cleanup_simulation()

            final_status = (
                agent.refresh_simulation_status()
            )

            results["final_status"] = final_status

            results["cleanup_success"] = (
                not final_status["gazebo"]["running"]
                and not final_status["px4"]["running"]
                and not agent.simulation_state.running
            )

            results["success"] = (
                results["success"]
                and results["cleanup_success"]
            )

        except Exception as error:

            results["cleanup_error"] = str(error)

            results["cleanup_success"] = False

            results["success"] = False

        results["duration_seconds"] = (
            time.monotonic() - start_time
        )

        results["llm_calls"] = adapter.call_count

    return results


def main():

    start_time = time.monotonic()

    results = []

    for experiment in EXPERIMENTS:

        print(
            f"\nSTARTING EXPERIMENT: "
            f"{experiment['name']}"
        )

        result = run_experiment(
            experiment
        )

        results.append(result)

        print("\nEXPERIMENT CHECKS")

        for name, passed in result["checks"].items():

            print(
                f"{name}: "
                f"{'PASS' if passed else 'FAIL'}"
            )

        if result["error"]:

            print(
                f"Error: {result['error']}"
            )

        if result["cleanup_error"]:

            print(
                f"Cleanup error: "
                f"{result['cleanup_error']}"
            )

        print(
            f"\nExperiment success: "
            f"{result['success']}"
        )

        # Do not start another simulation if
        # cleanup of the previous one failed.

        if not result["cleanup_success"]:

            print(
                "Stopping experiments because "
                "simulator cleanup failed."
            )

            break

    passed = sum(
        result["success"]
        for result in results
    )

    summary = {
        "experiment": "integrated_uav_failure_handling",
        "requested": len(EXPERIMENTS),
        "completed": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "incomplete": len(EXPERIMENTS) - len(results),
        "success": passed == len(EXPERIMENTS),
        "duration_seconds": (
            time.monotonic() - start_time
        ),
        "results": results
    }

    path = save_results(summary)

    print("\nEXPERIMENT SUMMARY")

    print(f"Requested: {summary['requested']}")

    print(f"Completed: {summary['completed']}")

    print(f"Passed: {summary['passed']}")

    print(f"Failed: {summary['failed']}")

    print(f"Incomplete: {summary['incomplete']}")

    print(f"Overall success: {summary['success']}")

    print(f"\nResults saved to: {path}")

    return 0 if summary["success"] else 1


if __name__ == "__main__":

    raise SystemExit(main())
