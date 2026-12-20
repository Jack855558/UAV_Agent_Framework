class ExperimentMetrics:

    def calculate_repair_metrics(self, agent_result):

        planning_history = agent_result.get(
            "planning_history", []
        )

        execution_history = agent_result.get(
            "history", []
        )

        planning_attempts = len(planning_history)

        planning_repairs = max(
            0,
            planning_attempts - 1
        )

        execution_retries = sum(
            1
            for record in execution_history
            if record.get("repair", {}).get("status")
            == "retry"
        )

        return {
            "planning_attempts": planning_attempts,
            "planning_repairs": planning_repairs,
            "execution_iterations": agent_result.get(
                "iterations", 0
            ),
            "execution_retries": execution_retries
        }


    def classify_failure(
        self,
        agent_result,
        evaluation
    ):

        if evaluation["task_success"]:

            return "none"

        if agent_result["success"]:

            return "task_mismatch"

        if agent_result.get("iterations", 0) == 0:

            return "planning_failure"

        observation = agent_result.get(
            "observation"
        ) or {}

        verification = agent_result.get(
            "verification"
        ) or {}

        if observation.get("success") is False:

            return "execution_failure"

        if verification.get("success") is False:

            return "verification_failure"

        return "unknown_failure"


    def calculate(self, agent_result, evaluation):

        repair_metrics = (
            self.calculate_repair_metrics(
                agent_result
            )
        )

        failure_category = self.classify_failure(
            agent_result,
            evaluation
        )

        return {
            **repair_metrics,
            "failure_category": failure_category
        }
