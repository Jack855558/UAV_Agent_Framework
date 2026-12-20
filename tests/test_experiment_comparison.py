from experiments.run_comparison import summarize_results

import pytest

from unittest.mock import patch, MagicMock

from adapters.mock import MockLLMAdapter

from experiments.runner import ExperimentRunner

from experiments.run_comparison import (
    EXPERIMENT_CONFIGURATIONS,
    summarize_results
)


def test_summarize_experiment_results():

    results = [
        {
            "evaluation": {
                "task_success": True,
                "agent_success": True
            },
            "planning_attempts": 1,
            "runtime_seconds": 2.0
        },
        {
            "evaluation": {
                "task_success": False,
                "agent_success": True
            },
            "planning_attempts": 3,
            "runtime_seconds": 4.0
        }
    ]

    summary = summarize_results(results)

    assert summary["total_tasks"] == 2
    assert summary["successful_tasks"] == 1
    assert summary["failed_tasks"] == 1
    assert summary["task_success_rate"] == 0.5
    assert summary["agent_success_rate"] == 1.0
    assert summary["average_planning_attempts"] == 2.0
    assert summary["average_runtime_seconds"] == 3.0


def test_comparison_has_four_configurations():

    assert set(EXPERIMENT_CONFIGURATIONS) == {
        "mock_baseline",
        "mock_feedback",
        "real_baseline",
        "real_feedback"
    }

def test_baseline_disables_repair():

    for name in (
        "mock_baseline",
        "real_baseline"
    ):

        settings = EXPERIMENT_CONFIGURATIONS[name]

        assert settings["max_plan_repairs"] == 0

        assert settings["max_iterations"] == 1

        assert (
            settings["enable_execution_repair"]
            is False
        )

def test_feedback_enables_repair():

    for name in (
        "mock_feedback",
        "real_feedback"
    ):

        settings = EXPERIMENT_CONFIGURATIONS[name]

        assert settings["max_plan_repairs"] == 2

        assert settings["max_iterations"] == 3

        assert (
            settings["enable_execution_repair"]
            is True
        )

def test_comparison_simulator_selection():

    for name, settings in (
        EXPERIMENT_CONFIGURATIONS.items()
    ):

        expected_mode = name.split("_")[0]

        assert (
            settings["simulation_mode"]
            == expected_mode
        )

def test_runner_passes_execution_settings():

    adapter = MockLLMAdapter()

    runner = ExperimentRunner(
        llm_adapter=adapter,
        max_plan_repairs=0,
        max_iterations=1,
        enable_execution_repair=False
    )

    mock_agent = MagicMock()

    mock_agent.run.return_value = {
        "success": True,
        "iterations": 1,
        "planning_history": [],
        "history": []
    }

    mock_agent.simulation_state.get_state.return_value = {
        "world_name": "research_world",
        "vehicles": [],
        "running": False
    }

    task = {
        "id": "config_001",
        "task": "Create research_world.",
        "category": "direct",
        "expected": {
            "world_name": "research_world"
        }
    }

    with patch(
        "experiments.runner.AgentLoop",
        return_value=mock_agent
    ) as mock_agent_class:

        result = runner.run_task(task)

    mock_agent_class.assert_called_once_with(
        llm_adapter=adapter,
        max_plan_repairs=0,
        simulation_mode="mock",
        max_iterations=1,
        enable_execution_repair=False
    )

    assert result["max_iterations"] == 1

    assert (
        result["enable_execution_repair"]
        is False
    )

def test_comparison_aggregates_metrics():

    results = [
        {
            "evaluation": {
                "task_success": True,
                "agent_success": True
            },
            "planning_attempts": 2,
            "runtime_seconds": 3.0,
            "metrics": {
                "planning_repairs": 1,
                "execution_retries": 0,
                "failure_category": "none"
            },
            "timing": {
                "total_seconds": 4.0
            }
        },
        {
            "evaluation": {
                "task_success": False,
                "agent_success": False
            },
            "planning_attempts": 3,
            "runtime_seconds": 5.0,
            "metrics": {
                "planning_repairs": 2,
                "execution_retries": 1,
                "failure_category": "execution_failure"
            },
            "timing": {
                "total_seconds": 6.0
            }
        }
    ]

    summary = summarize_results(results)

    assert summary["total_tasks"] == 2

    assert summary["successful_tasks"] == 1

    assert summary["task_success_rate"] == 0.5

    assert summary["total_planning_repairs"] == 3

    assert summary["total_execution_retries"] == 1

    assert summary["average_total_seconds"] == 5.0

    assert summary["failure_categories"] == {
        "execution_failure": 1
    }

def test_comparison_rejects_empty_results():

    with pytest.raises(
        ValueError,
        match="No experimental results."
    ):

        summarize_results([])


    