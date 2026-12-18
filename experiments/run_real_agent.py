import json

from adapters.ollama_adapter import OllamaAdapter
from agent.loop import AgentLoop

def main():

    adapter = OllamaAdapter(
        model="qwen2.5:3b"
    )

    agent = AgentLoop(
        llm_adapter=adapter,
        simulation_mode="real",
        max_iterations=3,
        max_plan_repairs=2,
        enable_execution_repair=True
    )

    try:

        print("\nUAV Agent Framework")
        print("Real Gazebo Simulation Mode")

        task = input("\nEnter simulation task: ")

        result = agent.run(task)

        print("\nFinal agent result:")

        print(json.dumps(result, indent=4))

        print("\nSimulation state:")

        print(
            json.dumps(
                agent.simulation_state.get_state(),
                indent=4
            )
        )

        if result["success"]:

            print("\nSimulation successfully verified.")

            input(
                "Press Enter to stop the simulation..."
            )

        else:

            print("\nSimulation task failed.")

    finally:

        agent.cleanup_simulation()

        print("\nSimulator cleanup complete.")

if __name__ == "__main__":

    main()