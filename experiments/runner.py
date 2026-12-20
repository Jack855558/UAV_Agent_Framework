from time import perf_counter

from agent.loop import AgentLoop
from experiments.evaluator import TaskEvaluator


class ExperimentRunner:

    
    def __init__(
        self,
        llm_adapter,
        max_plan_repairs=2,
        simulation_mode="mock"
    ):

        if simulation_mode not in ("mock", "real"):

            raise ValueError(
                "Simulation mode must be mock or real."
            )

        self.llm_adapter = llm_adapter

        self.max_plan_repairs = max_plan_repairs

        self.simulation_mode = simulation_mode

        self.evaluator = TaskEvaluator()

    
    def run_task(self, task):

        agent = AgentLoop(
            llm_adapter=self.llm_adapter,
            max_plan_repairs=self.max_plan_repairs,
            simulation_mode=self.simulation_mode
        )

        start_time = perf_counter()

        try:

            agent_result = agent.run(
                task["task"]
            )

            elapsed_time = (
                perf_counter() - start_time
            )

            simulation_state = (
                agent.simulation_state.get_state()
            )

            evaluation = self.evaluator.evaluate(
                task,
                simulation_state,
                agent_result
            )

            return {
                "task_id": task["id"],
                "task": task["task"],
                "category": task["category"],
                "simulation_mode": self.simulation_mode,
                "max_plan_repairs": self.max_plan_repairs,
                "runtime_seconds": elapsed_time,
                "planning_attempts": len(
                    agent_result["planning_history"]
                ),
                "execution_iterations": (
                    agent_result["iterations"]
                ),
                "simulation_state": simulation_state,
                "evaluation": evaluation,
                "agent_result": agent_result
            }

        finally:

            agent.cleanup_simulation()


    def run_all(self, tasks):

        results = []

        for task in tasks:

            result = self.run_task(task)

            results.append(result)

        return results