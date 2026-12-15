EXPERIMENT_TASKS = [
    {
        "id": "task_001",
        "category": "direct",
        "task": "Create a Gazebo world called research_lab.",
        "expected": {
            "world_name": "research_lab"
        }
    },
    {
        "id": "task_002",
        "category": "direct",
        "task": "Create a world named swarm_test.",
        "expected": {
            "world_name": "swarm_test"
        }
    },
    {
        "id": "task_003",
        "category": "paraphrased",
        "task": "Set up a simulation environment named drone_lab.",
        "expected": {
            "world_name": "drone_lab"
        }
    },
    {
        "id": "task_004",
        "category": "paraphrased",
        "task": "Initialize an empty environment called network_test.",
        "expected": {
            "world_name": "network_test"
        }
    },
    {
        "id": "task_005",
        "category": "contextual",
        "task": (
            "I am preparing a UAV research experiment. "
            "Create a simulation world named experiment_001."
        ),
        "expected": {
            "world_name": "experiment_001"
        }
    },
    {
        "id": "task_006",
        "category": "contextual",
        "task": (
            "For a future cybersecurity experiment, "
            "I need a world called security_lab."
        ),
        "expected": {
            "world_name": "security_lab"
        }
    }
]