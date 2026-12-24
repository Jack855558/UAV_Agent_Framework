
import json
import time

from datetime import datetime, timezone
from pathlib import Path

from adapters.ollama_adapter import OllamaAdapter
from agent.loop import AgentLoop


def save_results(results):

    directory = Path("experiments/results")
    directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S_%f")

    path = directory / (
        f"natural_language_uav_{timestamp}.json"
    )

    with path.open("w") as file:
        json.dump(results, file, indent=4)

    return path


def main():

    print("\nUAV Agent Framework")
    print("Natural Language Simulation Prototype")
    print("-" * 45)

    print("\nSupported capabilities:")
    print("  - Create a named UAV simulation")
    print("  - Deploy one X500 UAV")
    print("  - Graphical or headless execution")
    print("  - Automatic runtime verification")

    task = input("\nDescribe your simulation:\n> ").strip()

    if not task:
        print("A simulation request is required.")
        return 1

    adapter = OllamaAdapter()

    agent = AgentLoop(
        simulation_mode="uav",
        llm_adapter=adapter,
        max_iterations=3,
        max_plan_repairs=2,
        enable_execution_repair=True
    )

    results = {
        "experiment": "natural_language_uav_execution",
        "task": task,
        "model": adapter.model,
        "success": False,
        "agent_result": None,
        "simulation_state": None,
        "simulation_status": None,
        "execution_seconds": None,
        "error": None,
        "cleanup_success": False,
        "cleanup_error": None
    }

    start_time = time.monotonic()

    try:

        execution_start = time.monotonic()

        try:
            result = agent.run(task)

        finally:
            results["execution_seconds"] = (
                time.monotonic() - execution_start
            )

        results["agent_result"] = result

        status = agent.refresh_simulation_status()

        state = agent.simulation_state.get_state()

        results["simulation_status"] = status
        results["simulation_state"] = state

        results["success"] = (
            result["success"] is True
            and state["running"] is True
            and status["gazebo"]["running"] is True
            and status["px4"]["running"] is True
        )

        print("\nAGENT RESULT")
        print(json.dumps(result, indent=4))

        print("\nSIMULATION STATE")
        print(json.dumps(state, indent=4))

        print("\nEXECUTION SUMMARY")
        print("Agent success:", result["success"])
        print("Iterations:", result["iterations"])
        print("World:", state["world_name"])
        print("Vehicles:", state["vehicles"])
        print("Simulation running:", state["running"])

        print(
            "Execution seconds:",
            round(results["execution_seconds"], 2)
        )

        if results["success"]:

            print("\nSimulation verified successfully.")

            input(
                "\nPress Enter to stop the simulation..."
            )

        else:

            print("\nSimulation task failed.")

    except KeyboardInterrupt:

        results["error"] = "Execution interrupted."
        results["success"] = False

    except Exception as error:

        results["error"] = str(error)
        results["success"] = False

        print(f"\nExecution error: {error}")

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

        except Exception as error:

            results["cleanup_error"] = str(error)
            results["cleanup_success"] = False

        results["success"] = (
            results["success"]
            and results["cleanup_success"]
        )

        results["duration_seconds"] = (
            time.monotonic() - start_time
        )

        path = save_results(results)

        print("\nResults saved to:", path)
        print("Cleanup successful:", results["cleanup_success"])
        print("Overall success:", results["success"])

    return 0 if results["success"] else 1


if __name__ == "__main__":

    raise SystemExit(main())
