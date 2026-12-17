from adapters.mock import MockLLMAdapter
from experiments.runner import ExperimentRunner
from experiments.tasks import EXPERIMENT_TASKS

def test_runner_executes_single_task():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter()
    )

    task = {
        "id": "test_001",
        "category": "direct",
        "task": "Create a world called research_world.",
        "expected": {
            "world_name": "research_world"
        }
    }

    result = runner.run_task(task)

    assert result["task_id"] == "test_001"

    assert result["evaluation"]["task_success"] is True

    assert result["planning_attempts"] == 1

    assert result["execution_iterations"] == 1

def test_runner_detects_incorrect_configuration():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter()
    )

    task = EXPERIMENT_TASKS[0]

    result = runner.run_task(task)

    assert result["evaluation"]["agent_success"] is True

    assert result["evaluation"]["task_success"] is False

def test_runner_records_experiment_metrics():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter(),
        max_plan_repairs=0
    )

    result = runner.run_task(EXPERIMENT_TASKS[0])

    assert result["max_plan_repairs"] == 0

    assert result["runtime_seconds"] >= 0

    assert result["planning_attempts"] == 1

    assert "agent_result" in result

def test_runner_executes_multiple_tasks():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter()
    )

    results = runner.run_all(EXPERIMENT_TASKS)

    assert len(results) == len(EXPERIMENT_TASKS)

    for task, result in zip(EXPERIMENT_TASKS, results):

        assert result["task_id"] == task["id"]