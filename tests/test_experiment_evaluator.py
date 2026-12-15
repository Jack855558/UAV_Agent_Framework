from experiments.evaluator import TaskEvaluator
from experiments.tasks import EXPERIMENT_TASKS

def test_evaluator_accepts_correct_simulation():

    evaluator = TaskEvaluator()

    task = EXPERIMENT_TASKS[0]

    simulation_state = {
        "world_name": "research_lab"
    }

    agent_result = {
        "success": True
    }

    result = evaluator.evaluate(
        task,
        simulation_state,
        agent_result
    )

    assert result["task_success"] is True
    assert result["world_name_correct"] is True

def test_evaluator_detects_incorrect_simulation():

    evaluator = TaskEvaluator()

    task = EXPERIMENT_TASKS[0]

    simulation_state = {
        "world_name": "wrong_world"
    }

    agent_result = {
        "success": True
    }

    result = evaluator.evaluate(
        task,
        simulation_state,
        agent_result
    )

    assert result["agent_success"] is True
    assert result["task_success"] is False
    assert result["world_name_correct"] is False

def test_evaluator_detects_failed_execution():

    evaluator = TaskEvaluator()

    task = EXPERIMENT_TASKS[0]

    simulation_state = {
        "world_name": "research_lab"
    }

    agent_result = {
        "success": False
    }

    result = evaluator.evaluate(
        task,
        simulation_state,
        agent_result
    )

    assert result["agent_success"] is False
    assert result["world_name_correct"] is True
    assert result["task_success"] is False

def test_evaluator_detects_missing_world():

    evaluator = TaskEvaluator()

    task = EXPERIMENT_TASKS[0]

    simulation_state = {
        "world_name": None
    }

    agent_result = {
        "success": False
    }

    result = evaluator.evaluate(
        task,
        simulation_state,
        agent_result
    )

    assert result["task_success"] is False
    assert result["world_name_correct"] is False
    assert result["actual_world"] is None