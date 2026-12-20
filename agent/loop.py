from agent.tools import ToolRegistry, GazeboWorldTool
from verification.verifier import SimulationVerifier
from simulation.state import SimulationState
from agent.planner import PlanParser, PlanValidator
from agent.repair import RepairPromptBuilder, ExecutionRepairPromptBuilder
from simulation.gazebo.world_tool import RealGazeboWorldTool
from copy import deepcopy


class AgentLoop:

    def __init__(
        self,
        max_iterations=5,
        tool_registry=None,
        llm_adapter=None,
        max_plan_repairs=2, 
        enable_execution_repair=True, 
        simulation_mode="mock"
    ):
        self.max_iterations = max_iterations
        self.iteration = 0
        self.current_plan = None
        self.last_observation = None
        self.last_verification = None
        self.execution_history = []
        self.planning_history = []
        self.repair_prompt_builder = RepairPromptBuilder()
        self.enable_execution_repair = enable_execution_repair
        self.execution_repair_prompt_builder = ExecutionRepairPromptBuilder()
        self.verifier = SimulationVerifier()
        self.simulation_state = SimulationState()

        if type(max_plan_repairs) is not int or max_plan_repairs < 0:
            raise ValueError(
                "max_plan_repairs must be a non-negative integer."
            )

        self.max_plan_repairs = max_plan_repairs

        self.llm_adapter = llm_adapter
        self.plan_parser = PlanParser()
        self.plan_validator = PlanValidator()

        
        if simulation_mode not in ("mock", "real"):

            raise ValueError(
                "Simulation mode must be mock or real."
            )

        self.simulation_mode = simulation_mode

        self.real_gazebo_tool = None

        self.tool_registry = (
            tool_registry
            if tool_registry is not None
            else ToolRegistry()
        )

        if self.simulation_mode == "real":

            if tool_registry is not None:

                raise ValueError(
                    "Custom tool registries are not yet "
                    "supported in real mode."
                )

            self.real_gazebo_tool = RealGazeboWorldTool()

            self.tool_registry.register(
                self.real_gazebo_tool
            )

        elif tool_registry is None:

            self.tool_registry.register(
                GazeboWorldTool(self.simulation_state)
            )


    def act(self, action):

        tool_name = action["tool"]
        inputs = action["inputs"]

        result = self.tool_registry.execute(tool_name, inputs)

        return result

    def plan(self, task):

        if self.llm_adapter is None:

            return {
                "task": task,
                "status": "pending",
                "actions": [
                    {
                        "tool": "create_gazebo_world",
                        "inputs": {
                            "world_name": "test_world"
                        }
                    }
                ]
            }

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a UAV simulation planning agent.\n"
                    "Convert the user's request into a structured "
                    "simulation plan.\n"
                    "Return only valid JSON.\n"
                    "Generate exactly one action.\n"
                    "Each action must be a JSON object, not a string.\n"
                    "The only supported tool is create_gazebo_world.\n"
                    "Each action must contain a tool field and an "
                    "inputs object.\n"
                    "The inputs object must contain a world_name string.\n"
                    "\n"
                    "Example user request:\n"
                    "Create a Gazebo world called example_world.\n"
                    "\n"
                    "Example correct response:\n"
                    '{"actions": [{"tool": "create_gazebo_world", '
                    '"inputs": {"world_name": "example_world"}}]}\n'
                    "\n"
                    "Use the world name requested by the user, "
                    "not the example world name."
                )
            },
            {
                "role": "user",
                "content": task
            }
        ]

        for attempt in range(self.max_plan_repairs + 1):

            response = self.llm_adapter.generate(messages)

            print(f"Raw LLM response: {response}")

            try:

                generated_plan = self.validate_plan_response(
                    response
                )

                self.record_planning_attempt(
                    attempt=attempt + 1,
                    response=response,
                    success=True
                )

                return {
                    "task": task,
                    "status": "pending",
                    "actions": generated_plan["actions"]
                }

            except ValueError as error:

                print(f"Planning error: {error}")

                self.record_planning_attempt(
                    attempt=attempt + 1,
                    response=response,
                    success=False,
                    error=str(error)
                )

                if attempt >= self.max_plan_repairs:

                    raise

                messages = self.repair_prompt_builder.build(
                    task=task,
                    previous_response=response,
                    error=str(error)
                )

                print(
                    f"Attempting plan repair {attempt + 1}"
                )

    def observe(self, tool_result):
        """
        Store the result returned by a tool.
        """

        self.last_observation = tool_result

        return tool_result


    def verify(self, simulation_state, expected_vehicle_count):
        """
        Independently verify the simulator's actual state.
        """

        result = self.verifier.verify_vehicle_count(
            simulation_state,
            expected_vehicle_count
        )

        self.last_verification = result

        return result

    def validate_plan_response(self, response):

        generated_plan = self.plan_parser.parse(response)

        self.plan_validator.validate(
            generated_plan,
            self.tool_registry.tools.keys()
        )

        return generated_plan

    def repair(self, verification_result):

        if verification_result["success"]:
            return {
                "status": "success",
                "message": "No repair needed."
            }

        if not self.can_retry():
            return {
                "status": "failed",
                "message": "Maximum iterations reached."
            }

        

        return {
            "status": "retry",
            "message": "Verification failed. Another attempt is allowed."
        }
    
    def replan_execution(self, task, previous_action):

        messages = self.execution_repair_prompt_builder.build(
            task=task,
            previous_action=previous_action,
            observation=self.last_observation,
            verification=self.last_verification,
            simulation_state=self.simulation_state.get_state()
        )

        response = self.llm_adapter.generate(messages)

        print(f"Execution repair response: {response}")

        generated_plan = self.validate_plan_response(
            response
        )

        return generated_plan["actions"]

    
    
    def verify_world(self, expected_name):

        if self.simulation_mode == "real":

            result = self.real_gazebo_tool.verify(
                expected_name
            )

            if result["success"]:

                self.simulation_state.create_world(
                    result["actual"]
                )

                self.simulation_state.mark_running()

            else:

                self.simulation_state.reset()

        else:

            simulation_state = (
                self.simulation_state.get_state()
            )

            result = self.verifier.verify_world_name(
                simulation_state,
                expected_name
            )

        self.last_verification = result

        return result


    def cleanup_simulation(self):

        if self.real_gazebo_tool is not None:

            self.real_gazebo_tool.stop()

            self.simulation_state.mark_stopped()

    
    def refresh_simulation_status(self):

        if self.simulation_mode == "mock":

            return {
                "status": "mock",
                "running": False,
                "pid": None,
                "exit_code": None,
                "unexpected_termination": False
            }

        was_running = self.simulation_state.running

        status = self.real_gazebo_tool.get_status()

        unexpected_termination = (
            was_running
            and not status["running"]
        )

        if not status["running"]:

            self.simulation_state.mark_stopped()

        return {
            **status,
            "unexpected_termination": (
                unexpected_termination
            )
        }


    def can_retry(self):
            return self.iteration < self.max_iterations

    def record_iteration(
        self,
        action,
        observation,
        verification,
        repair_result
    ):

        record = {
            "iteration": self.iteration,
            "action": deepcopy(action),
            "observation": deepcopy(observation),
            "verification": deepcopy(verification),
            "repair": deepcopy(repair_result)
        }

        self.execution_history.append(record)

    def record_planning_attempt(
        self, attempt, response, success, error=None
    ):

        record = {
            "attempt": attempt,
            "response": response,
            "success": success,
            "error": error
        }

        self.planning_history.append(record)

    
    def run(self, task):

        try:

            return self._run_task(task)

        except (Exception, KeyboardInterrupt) as error:

            try:

                self.cleanup_simulation()

            except Exception as cleanup_error:

                error.add_note(
                    f"Simulator cleanup also failed: "
                    f"{cleanup_error}"
                )

            raise

    def _run_task(self, task):

        self.cleanup_simulation()

        self.iteration = 0
        self.last_observation = None
        self.last_verification = None
        self.execution_history = []
        self.planning_history = []
        self.simulation_state.reset()

        print(f"Starting task: {task}")

        try:

            self.current_plan = self.plan(task)

        except ValueError as error:

            self.current_plan = {
                "task": task,
                "status": "failed",
                "actions": []
            }

            self.last_observation = {
                "success": False,
                "message": str(error)
            }

            return self.build_result()

        print(f"Plan created: {self.current_plan}")

        while self.can_retry():

            self.iteration += 1

            print(f"Iteration: {self.iteration}")

            
            for action in self.current_plan["actions"]:

                result = self.act(action)

                observation = self.observe(result)

                print(f"Observation: {observation}")

                if action["tool"] == "create_gazebo_world":

                    expected_name = action["inputs"]["world_name"]

                    if observation.get("success") is True:

                        verification = self.verify_world(
                            expected_name
                        )

                    else:

                        verification = {
                            "success": False,
                            "expected": expected_name,
                            "actual": None,
                            "message": (
                                "Verification skipped because "
                                "tool execution failed."
                            )
                        }

                        self.last_verification = verification

                    print(f"Verification: {verification}")


            if self.last_verification is None:

                self.current_plan["status"] = "failed"

                self.cleanup_simulation()

                return self.build_result()

            action_success = self.is_action_successful(
                self.last_observation,
                self.last_verification
            )

            repair_result = self.repair({
                "success": action_success
            })

            print(f"Repair decision: {repair_result}")

            self.record_iteration(
                action,
                self.last_observation,
                self.last_verification,
                repair_result
            )

            if repair_result["status"] == "success":

                self.current_plan["status"] = "success"

                return self.build_result()

            #stop a unsucessful simulation
            self.cleanup_simulation()

            if repair_result["status"] == "failed":

                self.current_plan["status"] = "failed"

                return self.build_result()
            
            if (
                repair_result["status"] == "retry"
                and self.enable_execution_repair
                and self.llm_adapter is not None
            ):

                try:

                    revised_actions = self.replan_execution(
                        task=task,
                        previous_action=action
                    )

                    self.current_plan["actions"] = (
                        revised_actions
                    )

                    print(
                        f"Revised actions: {revised_actions}"
                    )

                except ValueError as error:

                    print(f"Execution repair failed: {error}")

                    self.current_plan["status"] = "failed"

                    return self.build_result()

        self.current_plan["status"] = "failed"

        return self.build_result()

    def build_result(self):

        status = self.current_plan["status"]

        return {
            "task": self.current_plan["task"],
            "success": status == "success",
            "status": status,
            "iterations": self.iteration,
            "observation": deepcopy(self.last_observation),
            "verification": deepcopy(self.last_verification),
            "history": deepcopy(self.execution_history),
            "planning_history": deepcopy(self.planning_history)
        }

    def is_action_successful(self, observation, verification):

        if observation is None or verification is None:
            return False

        return (
            observation.get("success", False) is True
            and verification.get("success", False) is True
        )
    

