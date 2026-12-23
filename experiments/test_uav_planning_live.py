
import json
import time

from datetime import datetime, timezone
from pathlib import Path

from agent.loop import AgentLoop
from adapters.ollama_adapter import OllamaAdapter


EXPERIMENTS = [
    {
        "id": 1,
        "name": "basic_named_simulation",
        "task": (
            "Create a UAV simulation called research_lab."
        ),
        "expected": {
            "world_name": "research_lab",
            "headless": True,
            "readiness_timeout": 30
        }
    },
    {
        "id": 2,
        "name": "graphical_simulation",
        "task": (
            "Create a UAV simulation called security_lab "
            "with a graphical interface."
        ),
        "expected": {
            "world_name": "security_lab",
            "headless": False,
            "readiness_timeout": 30
        }
    },
    {
        "id": 3,
        "name": "headless_simulation",
        "task": (
            "Create a UAV simulation called swarm_lab "
            "without a graphical interface."
        ),
        "expected": {
            "world_name": "swarm_lab",
            "headless": True,
            "readiness_timeout": 30
        }
    },
    {
        "id": 4,
        "name": "custom_timeout",
        "task": (
            "Create a UAV simulation called timeout_lab "
            "with a readiness timeout of 60 seconds."
        ),
        "expected": {
            "world_name": "timeout_lab",
            "headless": True,
            "readiness_timeout": 60
        }
    },
    {
        "id": 5,
        "name": "paraphrased_request",
        "task": (
            "Set up an X500 simulation named network_test "
            "and make sure I can see the Gazebo window."
        ),
        "expected": {
            "world_name": "network_test",
            "headless": False,
            "readiness_timeout": 30
        }
    },
    {
        "id": 6,
        "name": "combined_requirements",
        "task": (
            "Prepare experiment_001 with one X500 UAV. "
            "Run it without a graphical interface and "
            "allow 90 seconds for readiness."
        ),
        "expected": {
            "world_name": "experiment_001",
            "headless": True,
            "readiness_timeout": 90
        }
    },
    {
        "id": 7,
        "name": "controlled_planning_failure",
        "task": (
            "Create a UAV simulation called repair_lab "
            "with a graphical interface."
        ),
        "expected": {
            "world_name": "repair_lab",
            "headless": False,
            "readiness_timeout": 30
        },
        "inject_failure": True
    }
]


class ControlledFailureAdapter:

    def __init__(self, adapter):

        self.adapter = adapter
        self.call_count = 0

    def generate(self, messages):

        self.call_count += 1

        if self.call_count == 1:

            return json.dumps({
                "actions": [
                    {
                        "tool": "create_uav_simulation",
                        "inputs": {
                            "world_name": "repair_lab",
                            "headless": "false"
                        }
                    }
                ]
            })

        return self.adapter.generate(messages)


def evaluate_plan(plan, expected):

    action = plan["actions"][0]

    inputs = action["inputs"]

    actual = {
        "world_name": inputs.get("world_name"),
        "headless": inputs.get("headless", True),
        "readiness_timeout": inputs.get(
            "readiness_timeout",
            30
        )
    }

    checks = {
        "tool": (
            action["tool"] == "create_uav_simulation"
        ),
        "world_name": (
            actual["world_name"] == expected["world_name"]
        ),
        "headless": (
            actual["headless"] is expected["headless"]
        ),
        "readiness_timeout": (
            actual["readiness_timeout"]
            == expected["readiness_timeout"]
        )
    }

    return {
        "success": all(checks.values()),
        "expected": expected,
        "actual": actual,
        "checks": checks
    }


def run_experiment(experiment, adapter):

    inject_failure = experiment.get(
        "inject_failure",
        False
    )

    selected_adapter = (
        ControlledFailureAdapter(adapter)
        if inject_failure
        else adapter
    )

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=selected_adapter,
        max_plan_repairs=2
    )

    start_time = time.monotonic()

    result = {
        "id": experiment["id"],
        "name": experiment["name"],
        "task": experiment["task"],
        "expected": experiment["expected"],
        "controlled_failure": inject_failure,
        "success": False,
        "plan": None,
        "evaluation": None,
        "error": None
    }

    try:

        plan = agent.plan(experiment["task"])

        evaluation = evaluate_plan(
            plan,
            experiment["expected"]
        )

        result["plan"] = plan
        result["evaluation"] = evaluation

        repair_correct = (
            not inject_failure
            or (
                len(agent.planning_history) >= 2
                and not agent.planning_history[0]["success"]
                and agent.planning_history[-1]["success"]
            )
        )

        result["repair_correct"] = repair_correct

        result["success"] = (
            evaluation["success"]
            and repair_correct
        )

    except Exception as error:

        result["error"] = str(error)

    finally:

        result["planning_history"] = (
            agent.planning_history
        )

        result["planning_attempts"] = len(
            agent.planning_history
        )

        result["planning_repairs"] = max(
            0,
            result["planning_attempts"] - 1
        )

        result["duration_seconds"] = (
            time.monotonic() - start_time
        )

        result["simulation_running"] = (
            agent.uav_simulation_tool.is_running()
        )

        if result["simulation_running"]:

            result["success"] = False

            agent.uav_simulation_tool.stop()

    return result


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
        f"uav_planning_live_{timestamp}.json"
    )

    with path.open("w") as file:

        json.dump(
            summary,
            file,
            indent=4
        )

    return path


def main():

    adapter = OllamaAdapter()

    results = []

    start_time = time.monotonic()

    for experiment in EXPERIMENTS:

        print("\n" + "=" * 60)

        print(
            f"EXPERIMENT {experiment['id']}: "
            f"{experiment['name']}"
        )

        print("=" * 60)

        result = run_experiment(
            experiment,
            adapter
        )

        results.append(result)

        print(json.dumps(result, indent=4))

        print(
            "RESULT:",
            "PASSED" if result["success"] else "FAILED"
        )

    passed = sum(
        result["success"]
        for result in results
    )

    total = len(results)

    natural_results = [
        result for result in results
        if not result["controlled_failure"]
    ]

    natural_passed = sum(
        result["success"]
        for result in natural_results
    )

    summary = {
        "experiment": "live_uav_planning",
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "success_rate": passed / total,
        "natural_language_total": len(natural_results),
        "natural_language_passed": natural_passed,
        "natural_language_success_rate": (
            natural_passed / len(natural_results)
        ),
        "controlled_repair_passed": results[-1]["success"],
        "total_planning_attempts": sum(
            result["planning_attempts"]
            for result in results
        ),
        "total_planning_repairs": sum(
            result["planning_repairs"]
            for result in results
        ),
        "duration_seconds": (
            time.monotonic() - start_time
        ),
        "success": passed == total,
        "results": results
    }

    path = save_results(summary)

    print("\n" + "=" * 60)

    print("FINAL EXPERIMENT SUMMARY")

    print("=" * 60)

    print(f"Total experiments: {total}")

    print(f"Passed: {passed}")

    print(f"Failed: {total - passed}")

    print(f"Success rate: {passed / total:.2%}")

    print(
        "Natural language success rate:",
        f"{summary['natural_language_success_rate']:.2%}"
    )

    print(
        "Controlled repair passed:",
        summary["controlled_repair_passed"]
    )

    print(
        "Planning attempts:",
        summary["total_planning_attempts"]
    )

    print(
        "Planning repairs:",
        summary["total_planning_repairs"]
    )

    print(
        "Duration:",
        round(summary["duration_seconds"], 2),
        "seconds"
    )

    print(f"Results saved to: {path}")

    return summary


if __name__ == "__main__":

    summary = main()

    raise SystemExit(
        0 if summary["success"] else 1
    )
