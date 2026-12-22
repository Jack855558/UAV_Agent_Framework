
from simulation.gazebo.environment import GazeboEnvironment
from simulation.gazebo.process_manager import GazeboProcessManager
from simulation.gazebo.runtime_verifier import GazeboRuntimeVerifier
from simulation.gazebo.px4_world_builder import PX4WorldBuilder
from simulation.px4.process_manager import PX4ProcessManager
from simulation.px4.runtime_verifier import PX4RuntimeVerifier

class SimulationCoordinator:

    def __init__(
        self,
        environment_loader=None,
        world_builder=None,
        gazebo_manager=None,
        px4_manager=None,
        runtime_verifier=None,
        px4_runtime_verifier=None
    ):

        self.environment_loader = (
            environment_loader
            if environment_loader is not None
            else GazeboEnvironment()
        )

        self.world_builder = (
            world_builder
            if world_builder is not None
            else PX4WorldBuilder(
                template_path=(
                    self.environment_loader.px4_directory
                    / "Tools"
                    / "simulation"
                    / "gz"
                    / "worlds"
                    / "default.sdf"
                )
            )
        )

        self.gazebo_manager = (
            gazebo_manager
            if gazebo_manager is not None
            else GazeboProcessManager(
                environment_loader=self.environment_loader
            )
        )

        self.px4_manager = (
            px4_manager
            if px4_manager is not None
            else PX4ProcessManager(
                px4_directory=(
                    self.environment_loader.px4_directory
                ),
                environment_loader=self.environment_loader
            )
        )

        self.runtime_verifier = (
            runtime_verifier
            if runtime_verifier is not None
            else GazeboRuntimeVerifier(
                partition=self.gazebo_manager.partition
            )
        )

        self.px4_runtime_verifier = (
            px4_runtime_verifier
            if px4_runtime_verifier is not None
            else PX4RuntimeVerifier(
                process_manager=self.px4_manager
            )
        )

        self.world_name = None

        self.world_file = None


    def is_running(self):

        return (
            self.gazebo_manager.is_running()
            and self.px4_manager.is_running()
        )


    def get_status(self):

        return {
            "world_name": self.world_name,
            "world_file": (
                str(self.world_file)
                if self.world_file is not None
                else None
            ),
            "partition": self.gazebo_manager.partition,
            "running": self.is_running(),
            "gazebo": self.gazebo_manager.get_status(),
            "px4": self.px4_manager.get_status()
        }


    def stop(self):

        errors = []

        try:

            self.px4_manager.stop()

        except Exception as error:

            errors.append(
                f"PX4 cleanup failed: {error}"
            )

        try:

            self.gazebo_manager.stop()

        except Exception as error:

            errors.append(
                f"Gazebo cleanup failed: {error}"
            )

        if errors:

            raise RuntimeError(
                "; ".join(errors)
            )

        self.world_name = None

        self.world_file = None


    def start(
        self,
        world_name,
        headless=True,
        readiness_timeout=30
    ):

        if (
            self.gazebo_manager.process is not None
            or self.px4_manager.process is not None
        ):

            raise RuntimeError(
                "Previous simulation must be stopped first."
            )

        if readiness_timeout <= 0:

            raise ValueError(
                "Readiness timeout must be positive."
            )

        try:

            self.px4_manager.validate_installation()

            self.world_file = (
                self.world_builder.save_world(
                    world_name
                )
            )

            self.world_name = world_name

            gazebo_pid = self.gazebo_manager.start(
                self.world_file,
                headless=headless
            )

            readiness = (
                self.runtime_verifier.wait_for_px4_readiness(
                    world_name,
                    timeout=readiness_timeout
                )
            )

            if not readiness["success"]:

                raise RuntimeError(
                    readiness["message"]
                )

            if not self.gazebo_manager.is_running():

                raise RuntimeError(
                    "Gazebo terminated during initialization."
                )

            px4_pid = self.px4_manager.start_standalone(
                world_name=world_name,
                partition=self.gazebo_manager.partition
            )

            if not self.is_running():

                raise RuntimeError(
                    "Simulator terminated during startup."
                )

            return {
                "success": True,
                "message": "Simulator processes launched.",
                "world_name": self.world_name,
                "world_file": str(self.world_file),
                "partition": self.gazebo_manager.partition,
                "gazebo_pid": gazebo_pid,
                "px4_pid": px4_pid,
                "readiness": readiness
            }

        except (Exception, KeyboardInterrupt) as error:

            try:

                self.stop()

            except Exception as cleanup_error:

                error.add_note(
                    f"Cleanup error: {cleanup_error}"
                )

            raise

    def verify_simulation(
        self,
        expected_world,
        expected_vehicle="x500_0",
        expected_count=1,
        model_type="x500",
        required_topics=None,
        required_sensors=None,
        sample_interval=1.0
    ):

        checks = {}

        checks["initial_processes"] = {
            "success": self.is_running()
        }

        if not checks["initial_processes"]["success"]:

            return {
                "success": False,
                "checks": checks,
                "failed_checks": ["initial_processes"],
                "message": "Simulation is not running."
            }

        checks["world"] = (
            self.runtime_verifier.verify_world(
                expected_world
            )
        )

        checks["vehicle_identity"] = (
            self.runtime_verifier.verify_vehicle_identity(
                expected_vehicle
            )
        )

        checks["vehicle_count"] = (
            self.runtime_verifier.verify_vehicle_count(
                expected_count,
                model_type=model_type
            )
        )

        if required_topics is not None:

            checks["gazebo_topics"] = (
                self.runtime_verifier.verify_required_topics(
                    required_topics
                )
            )

        checks["px4_sensors"] = (
            self.px4_runtime_verifier.verify_required_sensors(
                required_sensors=required_sensors,
                sample_interval=sample_interval
            )
        )

        checks["final_processes"] = {
            "success": self.is_running()
        }

        failed_checks = [
            name
            for name, result in checks.items()
            if not result["success"]
        ]

        success = len(failed_checks) == 0

        return {
            "success": success,
            "checks": checks,
            "failed_checks": failed_checks,
            "message": (
                "Simulation verification passed."
                if success
                else "Simulation verification failed."
            )
        }
