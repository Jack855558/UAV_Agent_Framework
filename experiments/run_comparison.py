import json

from pathlib import Path
from datetime import datetime, timezone

from adapters.ollama_adapter import OllamaAdapter
from experiments.runner import ExperimentRunner
from experiments.tasks import EXPERIMENT_TASKS

from collections import Counter


EXPERIMENT_CONFIGURATIONS = {
    "mock_baseline": {
        "simulation_mode": "mock",
        "max_plan_repairs": 0,
        "max_iterations": 1,
        "enable_execution_repair": False
    },

    "mock_feedback": {
        "simulation_mode": "mock",
        "max_plan_repairs": 2,
        "max_iterations": 3,
        "enable_execution_repair": True
    },

    "real_baseline": {
        "simulation_mode": "real",
        "max_plan_repairs": 0,
        "max_iterations": 1,
        "enable_execution_repair": False
    },

    "real_feedback": {
        "simulation_mode": "real",
        "max_plan_repairs": 2,
        "max_iterations": 3,
        "enable_execution_repair": True
    }
}



def summarize_results(results):

    total = len(results)

    if total == 0:

        raise ValueError(
            "No experimental results."
        )

    successful = sum(
        result["evaluation"]["task_success"]
        for result in results
    )

    agent_successful = sum(
        result["evaluation"]["agent_success"]
        for result in results
    )

    total_attempts = sum(
        result["planning_attempts"]
        for result in results
    )

    total_runtime = sum(
        result["runtime_seconds"]
        for result in results
    )

    planning_repairs = sum(
        result.get("metrics", {}).get(
            "planning_repairs", 0
        )
        for result in results
    )

    execution_retries = sum(
        result.get("metrics", {}).get(
            "execution_retries", 0
        )
        for result in results
    )

    total_experiment_time = sum(
        result.get("timing", {}).get(
            "total_seconds",
            result["runtime_seconds"]
        )
        for result in results
    )

    failure_categories = Counter(
        result.get("metrics", {}).get(
            "failure_category",
            "unclassified"
        )
        for result in results
        if not result["evaluation"]["task_success"]
    )

    return {
        "total_tasks": total,
        "successful_tasks": successful,
        "failed_tasks": total - successful,

        "task_success_rate": successful / total,

        "agent_success_rate": (
            agent_successful / total
        ),

        "average_planning_attempts": (
            total_attempts / total
        ),

        "average_runtime_seconds": (
            total_runtime / total
        ),

        "total_planning_repairs": planning_repairs,

        "total_execution_retries": execution_retries,

        "average_total_seconds": (
            total_experiment_time / total
        ),

        "failure_categories": dict(
            failure_categories
        )
    }


def main():

    model = "qwen2.5:3b"

    adapter = OllamaAdapter(
        model=model
    )

    comparison = {
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "model": model,

        "configurations": {}
    }

    for name, settings in (
        EXPERIMENT_CONFIGURATIONS.items()
    ):

        print(
            f"\nRunning configuration: {name}"
        )

        runner = ExperimentRunner(
            llm_adapter=adapter,
            **settings
        )

        results = runner.run_all(
            EXPERIMENT_TASKS
        )

        summary = summarize_results(
            results
        )

        comparison["configurations"][name] = {
            **settings,
            "summary": summary,
            "results": results
        }

        print("\nSummary:")

        print(
            json.dumps(
                summary,
                indent=4
            )
        )

        save_results(comparison)

def save_results(comparison):

    output_directory = Path("experiments/results")

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    output_file = output_directory / (
        f"comparison_{timestamp}.json"
    )

    with output_file.open("w", encoding="utf-8") as file:

        json.dump(comparison, file, indent=4)

    print(f"\nResults saved to: {output_file}")

if __name__ == "__main__":

    main()