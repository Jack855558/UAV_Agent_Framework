import pytest

from unittest.mock import patch, MagicMock

from adapters.mock import MockLLMAdapter

from experiments.runner import ExperimentRunner

TEST_TASK = {
    "id": "test_001",
    "task": "Create a Gazebo world called research_world.",
    "category": "direct",
    "expected": {
        "world_name": "research_world"
    }
}

def test_experiment_runner_defaults_to_mock():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter()
    )

    assert runner.simulation_mode == "mock"

def test_experiment_runner_accepts_real_mode():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter(),
        simulation_mode="real"
    )

    assert runner.simulation_mode == "real"

def test_experiment_runner_rejects_invalid_mode():

    with pytest.raises(ValueError):

        ExperimentRunner(
            llm_adapter=MockLLMAdapter(),
            simulation_mode="invalid"
        )

def test_experiment_records_simulation_state():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter()
    )

    result = runner.run_task(TEST_TASK)

    assert result["simulation_mode"] == "mock"

    assert (
        result["simulation_state"]["world_name"]
        == "research_world"
    )

    assert result["simulation_state"]["running"] is False

def test_real_experiment_runner_cleans_up():

    adapter = MockLLMAdapter()

    runner = ExperimentRunner(
        llm_adapter=adapter,
        simulation_mode="real"
    )

    mock_agent = MagicMock()

    mock_agent.run.return_value = {
        "success": True,
        "status": "success",
        "iterations": 1,
        "planning_history": []
    }

    mock_agent.simulation_state.get_state.return_value = {
        "world_name": "research_world",
        "vehicles": [],
        "running": True
    }

    with patch(
        "experiments.runner.AgentLoop",
        return_value=mock_agent
    ) as mock_agent_class:

        result = runner.run_task(TEST_TASK)

    mock_agent_class.assert_called_once_with(
        llm_adapter=adapter,
        max_plan_repairs=2,
        simulation_mode="real",
        max_iterations=5,
        enable_execution_repair=True
    )

    assert result["simulation_mode"] == "real"

    assert result["evaluation"]["task_success"] is True

    assert result["simulation_state"]["running"] is True

    mock_agent.cleanup_simulation.assert_called_once()

def test_experiment_cleans_up_after_exception():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter(),
        simulation_mode="real"
    )

    mock_agent = MagicMock()

    mock_agent.run.side_effect = RuntimeError(
        "Experiment failed."
    )

    with patch(
        "experiments.runner.AgentLoop",
        return_value=mock_agent
    ):

        with pytest.raises(
            RuntimeError,
            match="Experiment failed."
        ):

            runner.run_task(TEST_TASK)

    mock_agent.cleanup_simulation.assert_called_once()

def test_experiment_cleans_up_after_evaluation_failure():

    runner = ExperimentRunner(
        llm_adapter=MockLLMAdapter()
    )

    mock_agent = MagicMock()

    with (
        patch(
            "experiments.runner.AgentLoop",
            return_value=mock_agent
        ),
        patch.object(
            runner.evaluator,
            "evaluate",
            side_effect=RuntimeError(
                "Evaluation failed."
            )
        )
    ):

        with pytest.raises(
            RuntimeError,
            match="Evaluation failed."
        ):

            runner.run_task(TEST_TASK)

    mock_agent.cleanup_simulation.assert_called_once()