
import json
import time

from datetime import datetime, timezone
from pathlib import Path

from agent.loop import AgentLoop


TASK = (
    "Create a UAV simulation called security_lab "
    "with a graphical interface."
)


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
                        "world_name": "security_lab",
                        "headless": False,
                        "readiness_timeout": 30
                    }
                }
            ]
        })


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
        f"agent_uav_live_{timestamp}.json"
    )

    with path.open("w") as file:

        json.dump(
            results,
            file,
            indent=4
        )

    return path


def main():

    adapter = ControlledLLMAdapter()

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_iterations=1,
        max_plan_repairs=0,
        enable_execution_repair=False
    )

    results = {
        "experiment": "integrated_uav_agent",
        "task": TASK,
        "adapter": "controlled",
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

        print("\nSTARTING INTEGRATED UAV AGENT")

        result = agent.run(TASK)

        results["agent_result"] = result

        state = agent.simulation_state.get_state()

        status = agent.refresh_simulation_status()

        results["simulation_state"] = (
            agent.simulation_state.get_state()
        )

        results["simulation_status"] = status

        observation = result.get("observation") or {}

        verification = result.get("verification") or {}

        checks = {
            "agent_success": (
                result["success"] is True
            ),
            "single_iteration": (
                result["iterations"] == 1
            ),
            "startup_success": (
                observation.get(
                    "startup", {}
                ).get("success") is True
            ),
            "initialization_success": (
                observation.get(
                    "initialization", {}
                ).get("success") is True
            ),
            "verification_success": (
                verification.get("success") is True
            ),
            "correct_world": (
                state["world_name"] == "security_lab"
            ),
            "correct_vehicle": (
                state["vehicles"] == ["x500_0"]
            ),
            "verified_state_running": (
                state["running"] is True
            ),
            "gazebo_running": (
                status["gazebo"]["running"] is True
            ),
            "px4_running": (
                status["px4"]["running"] is True
            ),
            "single_llm_call": (
                adapter.call_count == 1
            ),
            "execution_history_recorded": (
                len(result["history"]) == 1
            ),
            "planning_history_recorded": (
                len(result["planning_history"]) == 1
            )
        }

        results["checks"] = checks

        results["success"] = all(
            checks.values()
        )

        print("\nAGENT RESULT")

        print(json.dumps(
            result,
            indent=4
        ))

        print("\nSIMULATION STATE")

        print(json.dumps(
            state,
            indent=4
        ))

        print("\nEXPERIMENT CHECKS")

        for name, passed in checks.items():

            print(
                f"{name}: "
                f"{'PASS' if passed else 'FAIL'}"
            )

        if results["success"]:

            print(
                "\nINTEGRATED AGENT EXECUTION PASSED"
            )

            input(
                "\nInspect the Gazebo simulation. "
                "Press Enter to stop it..."
            )

    except Exception as error:

        results["success"] = False

        results["error"] = str(error)

        print(f"\nExperiment failed: {error}")

    except KeyboardInterrupt:

        results["success"] = False

        results["error"] = "Experiment interrupted."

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

            cleanup_success = (
                not final_status["gazebo"]["running"]
                and not final_status["px4"]["running"]
                and not agent.simulation_state.running
            )

            results["cleanup_success"] = (
                cleanup_success
            )

            results["success"] = (
                results["success"]
                and cleanup_success
            )

        except Exception as error:

            results["cleanup_error"] = str(error)

            results["cleanup_success"] = False

            results["success"] = False

        results["duration_seconds"] = (
            time.monotonic() - start_time
        )

        results["llm_calls"] = adapter.call_count

        path = save_results(results)

        print(f"\nResults saved to: {path}")

        print(
            f"Overall success: "
            f"{results['success']}"
        )

    return 0 if results["success"] else 1


if __name__ == "__main__":

    raise SystemExit(main())
