import json

from agent.loop import AgentLoop
from adapters.ollama_adapter import OllamaAdapter


def main():

    adapter = OllamaAdapter()

    agent = AgentLoop(
        llm_adapter=adapter
    )

    task = input("Enter a simulation task: ")

    result = agent.run(task)

    print("\nFinal result:")

    print(json.dumps(result, indent=4))


if __name__ == "__main__":

    main()