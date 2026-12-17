from experiments.run_comparison import summarize_results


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

    