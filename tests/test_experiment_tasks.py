from experiments.tasks import EXPERIMENT_TASKS

def test_experiment_dataset_is_not_empty():

    assert len(EXPERIMENT_TASKS) > 0

def test_experiment_task_ids_are_unique():

    task_ids = [
        task["id"]
        for task in EXPERIMENT_TASKS
    ]

    assert len(task_ids) == len(set(task_ids))

def test_experiment_tasks_have_required_fields():

    required_fields = {
        "id",
        "category",
        "task",
        "expected"
    }

    for task in EXPERIMENT_TASKS:

        assert required_fields.issubset(task.keys())

def test_experiment_tasks_have_expected_world_names():

    for task in EXPERIMENT_TASKS:

        world_name = task["expected"]["world_name"]

        assert isinstance(world_name, str)
        assert world_name.strip()