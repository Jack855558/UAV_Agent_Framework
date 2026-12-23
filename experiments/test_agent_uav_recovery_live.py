
import json
import time

from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from agent.loop import AgentLoop


TASK = (
    "Create a headless UAV simulation "
    "called recovery_lab."
)


CONFIGURATIONS = [
    {
        "name": "single_attempt",
        "max_iterations": 1,
        "enable_execution_repair": False,
        "expected_success": False,
        "expected_iterations": 1,
        "expected_llm_calls": 1,
        "expected_timeout": 30
    },
    {
        "name": "blind_retry",
        "max_iterations": 2,
        "enable_execution_repair": False,
        "expected_success": True,
        "expected_iterations": 2,
        "expected_llm_calls": 1,
        "expected_timeout": 30
    },
    {
        "name": "feedback_repair",
        "max_iterations": 2,
        "enable_execution_repair": True,
        "expected_success": True,
        "expected_iterations": 2,
        "expected_llm_calls": 2,
        "expected_timeout": 60
    }
]


class ControlledLLMAdapter:

    def __init__(self):

        self.call_count = 0

        self.messages_history = []

    def generate(self, messages):

        self.call_count += 1

        self.messages_history.append(
            deepcopy(messages)
        )

        timeout = (
            30 if self.call_count == 1 else 60
        )

        return json.dumps({
            "actions": [
                {
                    "tool": "create_uav_simulation",
                    "inputs": {
                        "world_name": "recovery_lab",
                        "headless": True,
                        "readiness_timeout": timeout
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
        f"agent_uav_recovery_live_{timestamp}.json"
    )

    with path.open("w") as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    return path


def evaluate_experiment(
    configuration,
    result,
    state,
    status,
    adapter,
    startup_attempts
):

    history = result.get("history", [])

    first_attempt = (
        history[0] if history else {}
    )

    last_attempt = (
        history[-1] if history else {}
    )

    first_observation = (
        first_attempt.get("observation") or {}
    )

    final_inputs = (
        last_attempt.get("action", {})
        .get("inputs", {})
    )

    expected_success = (
        configuration["expected_success"]
    )

    checks = {
        "expected_agent_outcome": (
            result["success"] is expected_success
        ),
        "expected_iteration_count": (
            result["iterations"]
            == configuration["expected_iterations"]
        ),
        "expected_llm_calls": (
            adapter.call_count
            == configuration["expected_llm_calls"]
        ),
        "expected_startup_attempts": (
            startup_attempts
            == configuration["expected_iterations"]
        ),
        "execution_history_complete": (
            len(history)
            == configuration["expected_iterations"]
        ),
        "first_failure_preserved": (
            first_observation.get("success") is False
            and "Controlled first-attempt startup failure"
            in first_observation.get("message", "")
        ),
        "final_configuration_correct": (
            final_inputs.get("readiness_timeout")
            == configuration["expected_timeout"]
        )
    }

    if expected_success:

        verification = (
            result.get("verification") or {}
        )

        checks["first_attempt_retry"] = (
            first_attempt.get("repair", {})
            .get("status") == "retry"
        )

        checks["final_attempt_success"] = (
            last_attempt.get("repair", {})
            .get("status") == "success"
        )

        checks["runtime_verification_success"] = (
            verification.get("success") is True
        )

        checks["correct_world"] = (
            state["world_name"] == "recovery_lab"
        )

        checks["correct_vehicle"] = (
            state["vehicles"] == ["x500_0"]
        )

        checks["verified_state_running"] = (
            state["running"] is True
        )

        checks["gazebo_running"] = (
            status["gazebo"]["running"] is True
        )

        checks["px4_running"] = (
            status["px4"]["running"] is True
        )

    else:

        checks["iteration_budget_enforced"] = (
            last_attempt.get("repair", {})
            .get("status") == "failed"
        )

        checks["internal_state_not_running"] = (
            state["running"] is False
        )

        checks["gazebo_stopped"] = (
            status["gazebo"]["running"] is False
        )

        checks["px4_stopped"] = (
            status["px4"]["running"] is False
        )

    if configuration["enable_execution_repair"]:

        repair_messages = (
            adapter.messages_history[1]
            if len(adapter.messages_history) > 1
            else []
        )

        repair_content = "\n".join(
            message["content"]
            for message in repair_messages
        )

        checks["failure_evidence_sent_to_llm"] = (
            "Controlled first-attempt startup failure"
            in repair_content
        )

        checks["original_task_preserved"] = (
            TASK in repair_content
        )

        checks["previous_action_provided"] = (
            "Previous action:" in repair_content
        )

    return checks


def run_experiment(configuration):

    adapter = ControlledLLMAdapter()

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_iterations=configuration["max_iterations"],
        max_plan_repairs=0,
        enable_execution_repair=(
            configuration["enable_execution_repair"]
        )
    )

    coordinator = (
        agent.uav_simulation_tool.coordinator
    )

    original_start = (
        coordinator.px4_manager.start_standalone
    )

    startup_attempts = 0

    def start_with_first_failure(*args, **kwargs):

        nonlocal startup_attempts

        startup_attempts += 1

        if startup_attempts == 1:

            raise RuntimeError(
                "Controlled first-attempt startup failure."
            )

        return original_start(
            *args,
            **kwargs
        )

    results = {
        "configuration": configuration,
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

        with patch.object(
            coordinator.px4_manager,
            "start_standalone",
            side_effect=start_with_first_failure
        ):

            execution_start = time.monotonic()

            result = agent.run(TASK)

            results["execution_seconds"] = (
                time.monotonic() - execution_start
            )

        status = agent.refresh_simulation_status()

        state = agent.simulation_state.get_state()

        results["agent_result"] = result

        results["simulation_state"] = state

        results["simulation_status"] = status

        checks = evaluate_experiment(
            configuration,
            result,
            state,
            status,
            adapter,
            startup_attempts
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

            results["final_state"] = (
                agent.simulation_state.get_state()
            )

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

        results["startup_attempts"] = (
            startup_attempts
        )

        results["llm_calls"] = (
            adapter.call_count
        )

        results["llm_messages"] = (
            adapter.messages_history
        )

        results["duration_seconds"] = (
            time.monotonic() - start_time
        )

    return results


def main():

    start_time = time.monotonic()

    results = []

    for configuration in CONFIGURATIONS:

        print(
            f"\nSTARTING EXPERIMENT: "
            f"{configuration['name']}"
        )

        result = run_experiment(
            configuration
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
        "experiment": "integrated_uav_execution_recovery",
        "task": TASK,
        "adapter": "controlled",
        "requested": len(CONFIGURATIONS),
        "completed": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "incomplete": (
            len(CONFIGURATIONS) - len(results)
        ),
        "success": passed == len(CONFIGURATIONS),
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
