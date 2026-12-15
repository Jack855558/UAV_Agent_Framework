class TaskEvaluator:

    def evaluate(self, task, simulation_state, agent_result):

        expected_world = task["expected"]["world_name"]

        actual_world = simulation_state.get("world_name")

        world_name_correct = expected_world == actual_world

        agent_success = agent_result["success"]

        task_success = agent_success and world_name_correct

        return {
            "task_id": task["id"],
            "category": task["category"],
            "agent_success": agent_success,
            "task_success": task_success,
            "expected_world": expected_world,
            "actual_world": actual_world,
            "world_name_correct": world_name_correct
        }