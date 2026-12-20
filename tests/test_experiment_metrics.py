from experiments.metrics import ExperimentMetrics

from experiments.runner import ExperimentRunner

from adapters.mock import MockLLMAdapter

def test_metrics_calculate_planning_repairs():

    metrics = ExperimentMetrics()

    agent_result = {
        "planning_history": [
            {"success": False},
            {"success": False},
            {"success": True}
        ],
        "iterations": 1,
        "history": []
    }

    result = metrics.calculate_repair_metrics(
        agent_result
    )

    assert result["planning_attempts"] == 3

    assert result["planning_repairs"] == 2

def test_metrics_handle_zero_planning_attempts():

    metrics = ExperimentMetrics()

    result = metrics.calculate_repair_metrics({})

    assert result["planning_attempts"] == 0

    assert result["planning_repairs"] == 0

def test_metrics_calculate_execution_retries():

    metrics = ExperimentMetrics()

    agent_result = {
        "iterations": 3,
        "history": [
            {"repair": {"status": "retry"}},
            {"repair": {"status": "retry"}},
            {"repair": {"status": "success"}}
        ]
    }

    result = metrics.calculate_repair_metrics(
        agent_result
    )

    assert result["execution_iterations"] == 3

    assert result["execution_retries"] == 2

def test_metrics_classify_success():

    metrics = ExperimentMetrics()

    category = metrics.classify_failure(
        agent_result={"success": True},
        evaluation={"task_success": True}
    )

    assert category == "none"

def test_metrics_classify_task_mismatch():

    metrics = ExperimentMetrics()

    category = metrics.classify_failure(
        agent_result={"success": True},
        evaluation={"task_success": False}
    )

    assert category == "task_mismatch"

def test_metrics_classify_planning_failure():

    metrics = ExperimentMetrics()

    category = metrics.classify_failure(
        agent_result={
            "success": False,
            "iterations": 0
        },
        evaluation={
            "task_success": False
        }
    )

    assert category == "planning_failure"

def test_metrics_classify_execution_failure():

    metrics = ExperimentMetrics()

    category = metrics.classify_failure(
        agent_result={
            "success": False,
            "iterations": 1,
            "observation": {
                "success": False
            }
        },
        evaluation={
            "task_success": False
        }
    )

    assert category == "execution_failure"

def test_metrics_classify_verification_failure():

    metrics = ExperimentMetrics()

    category = metrics.classify_failure(
        agent_result={
            "success": False,
            "iterations": 1,
            "observation": {
                "success": True
            },
            "verification": {
                "success": False
            }
        },
        evaluation={
            "task_success": False
        }
    )

    assert category == "verification_failure"

def test_metrics_classify_unknown_failure():

    metrics = ExperimentMetrics()

    category = metrics.classify_failure(
        agent_result={
            "success": False,
            "iterations": 1
        },
        evaluation={
            "task_success": False
        }
    )

    assert category == "unknown_failure"

def test_experiment_runner_records_metrics():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter()
    )

    task = {
        "id": "metrics_001",
        "task": "Create a world called research_world.",
        "category": "direct",
        "expected": {
            "world_name": "research_world"
        }
    }

    result = runner.run_task(task)

    metrics = result["metrics"]

    assert metrics["planning_attempts"] == 1

    assert metrics["planning_repairs"] == 0

    assert metrics["execution_iterations"] == 1

    assert metrics["execution_retries"] == 0

    assert metrics["failure_category"] == "none"

def test_experiment_runner_records_timing():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter()
    )

    task = {
        "id": "timing_001",
        "task": "Create a world called research_world.",
        "category": "direct",
        "expected": {
            "world_name": "research_world"
        }
    }

    result = runner.run_task(task)

    timing = result["timing"]

    assert timing["agent_seconds"] >= 0

    assert timing["evaluation_seconds"] >= 0

    assert timing["cleanup_seconds"] >= 0

    assert timing["total_seconds"] >= (
        timing["agent_seconds"]
        + timing["evaluation_seconds"]
        + timing["cleanup_seconds"]
    )

    assert (
        result["runtime_seconds"]
        == timing["agent_seconds"]
    )