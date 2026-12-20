from time import perf_counter

from agent.loop import AgentLoop
from experiments.evaluator import TaskEvaluator
from experiments.metrics import ExperimentMetrics


class ExperimentRunner:
    
    def __init__(
        self,
        llm_adapter,
        max_plan_repairs=2,
        simulation_mode="mock",
        max_iterations=5,
        enable_execution_repair=True
    ):

        if simulation_mode not in ("mock", "real"):

            raise ValueError(
                "Simulation mode must be mock or real."
            )

        self.llm_adapter = llm_adapter

        self.max_plan_repairs = max_plan_repairs

        self.simulation_mode = simulation_mode

        self.max_iterations = max_iterations

        self.enable_execution_repair = (
            enable_execution_repair
        )

        self.evaluator = TaskEvaluator()

        self.metrics = ExperimentMetrics()

    
    
    def run_task(self, task):

        agent = AgentLoop(
            llm_adapter=self.llm_adapter,
            max_plan_repairs=self.max_plan_repairs,
            simulation_mode=self.simulation_mode,
            max_iterations=self.max_iterations,
            enable_execution_repair=(
                self.enable_execution_repair
            )
        )

        start_time = perf_counter()

        try:

            agent_result = agent.run(
                task["task"]
            )

            elapsed_time = (
                perf_counter() - start_time
            )

            evaluation_start = perf_counter()

            simulation_state = (
                agent.simulation_state.get_state()
            )

            evaluation = self.evaluator.evaluate(
                task,
                simulation_state,
                agent_result
            )

            metrics = self.metrics.calculate(
                agent_result,
                evaluation
            )

            evaluation_time = (
                perf_counter() - evaluation_start
            )

        except (Exception, KeyboardInterrupt) as error:

            try:

                agent.cleanup_simulation()

            except Exception as cleanup_error:

                error.add_note(
                    f"Simulator cleanup also failed: "
                    f"{cleanup_error}"
                )

            raise

        cleanup_start = perf_counter()

        agent.cleanup_simulation()

        cleanup_time = (
            perf_counter() - cleanup_start
        )

        total_time = perf_counter() - start_time

        return {
            "task_id": task["id"],
            "task": task["task"],
            "category": task["category"],
            "simulation_mode": self.simulation_mode,
            "max_plan_repairs": self.max_plan_repairs,
            "max_iterations": self.max_iterations,

            "enable_execution_repair": (
                self.enable_execution_repair
            ),
            "runtime_seconds": elapsed_time,
            "planning_attempts": len(
                agent_result["planning_history"]
            ),
            "execution_iterations": (
                agent_result["iterations"]
            ),
            "simulation_state": simulation_state,
            "evaluation": evaluation,
            "metrics": metrics,
            "timing": {
                "agent_seconds": elapsed_time,
                "evaluation_seconds": evaluation_time,
                "cleanup_seconds": cleanup_time,
                "total_seconds": total_time
            },
            "agent_result": agent_result
        }


    def run_all(self, tasks):

        results = []

        for task in tasks:

            result = self.run_task(task)

            results.append(result)

        return results