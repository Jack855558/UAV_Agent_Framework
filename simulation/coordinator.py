import math
import time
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
        px4_runtime_verifier=None, 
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

        self.additional_px4_managers = []

        self.vehicle_count = 1

        self.spacing_m = None


    def is_running(self):

        return (
            self.gazebo_manager.is_running()
            and all(
                manager.is_running()
                for manager in self.get_px4_managers()
            )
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

    def get_swarm_status(self):

        return {
            **self.get_status(),
            "vehicle_count": self.vehicle_count,
            "spacing_m": self.spacing_m,
            "px4_instances": {
                f"x500_{manager.instance_id}": (
                    manager.get_status()
                )
                for manager in self.get_px4_managers()
            }
        }
    
    def stop(self):

        errors = []

        for manager in reversed(
            self.additional_px4_managers
        ):

            try:
                manager.stop()

            except Exception as error:

                errors.append(
                    f"Additional PX4 cleanup failed: {error}"
                )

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
            raise RuntimeError("; ".join(errors))

        self.additional_px4_managers = []
        self.vehicle_count = 1
        self.spacing_m = None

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

    
    def start_swarm(
        self,
        world_name,
        vehicle_count=3,
        spacing_m=3.0,
        headless=True,
        readiness_timeout=60
    ):

        self.validate_swarm_configuration(
            vehicle_count,
            spacing_m
        )

        if self.additional_px4_managers:
            raise RuntimeError(
                "Previous swarm must be stopped first."
            )

        if (
            self.gazebo_manager.process is not None
            or self.px4_manager.process is not None
        ):
            raise RuntimeError(
                "Previous simulation must be stopped first."
            )

        if (
            isinstance(readiness_timeout, bool)
            or not isinstance(
                readiness_timeout, (int, float)
            )
            or not math.isfinite(readiness_timeout)
            or not 0 < readiness_timeout <= 120
        ):
            raise ValueError("Invalid readiness timeout.")

        try:

            startup = self.start(
                world_name=world_name,
                headless=headless,
                readiness_timeout=readiness_timeout
            )

            self.vehicle_count = vehicle_count
            self.spacing_m = spacing_m

            self.wait_for_vehicle(
                "x500_0",
                timeout=readiness_timeout
            )

            pids = {
                "x500_0": startup["px4_pid"]
            }

            for instance_id in range(1, vehicle_count):

                manager = PX4ProcessManager(
                    px4_directory=(
                        self.environment_loader.px4_directory
                    ),
                    environment_loader=(
                        self.environment_loader
                    ),
                    instance_id=instance_id,
                    spawn_position=(
                        instance_id * spacing_m,
                        0,
                        0
                    )
                )

                self.additional_px4_managers.append(
                    manager
                )

                vehicle_name = f"x500_{instance_id}"

                pid = manager.start_standalone(
                    world_name=world_name,
                    partition=self.gazebo_manager.partition
                )

                pids[vehicle_name] = pid

                self.wait_for_vehicle(
                    vehicle_name,
                    timeout=readiness_timeout
                )

            return {
                **startup,
                "vehicle_count": vehicle_count,
                "spacing_m": spacing_m,
                "vehicles": self.get_vehicle_names(),
                "px4_pids": pids,
                "message": "Swarm processes launched."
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


    def verify_swarm(
        self,
        expected_world,
        expected_count,
        expected_spacing,
        required_sensors=None,
        sample_interval=1.0,
        tolerance=0.1
    ):

        self.validate_swarm_configuration(
            expected_count,
            expected_spacing
        )

        checks = {}

        checks["initial_processes"] = {
            "success": self.is_running()
        }

        if not checks["initial_processes"]["success"]:

            return {
                "success": False,
                "checks": checks,
                "failed_checks": ["initial_processes"],
                "message": "Swarm is not running."
            }

        expected_names = [
            f"x500_{index}"
            for index in range(expected_count)
        ]

        managers = self.get_px4_managers()

        checks["world"] = (
            self.runtime_verifier.verify_world(
                expected_world
            )
        )

        checks["vehicle_count"] = (
            self.runtime_verifier.verify_vehicle_count(
                expected_count,
                model_type="x500"
            )
        )

        actual_names = (
            checks["vehicle_count"].get("vehicles") or []
        )

        checks["vehicle_identity"] = {
            "success": (
                set(actual_names) == set(expected_names)
            ),
            "expected": expected_names,
            "actual": actual_names
        }

        instance_ids = [
            manager.instance_id
            for manager in managers
        ]

        pids = [
            manager.process.pid
            for manager in managers
            if manager.process is not None
        ]

        checks["independent_processes"] = {
            "success": (
                instance_ids == list(range(expected_count))
                and len(pids) == expected_count
                and len(set(pids)) == expected_count
            ),
            "instance_ids": instance_ids,
            "pids": pids
        }

        checks["spacing"] = (
            self.runtime_verifier.verify_vehicle_spacing(
                expected_names,
                expected_spacing,
                tolerance=tolerance
            )
        )

        sensor_results = {}

        for manager in managers:

            name = f"x500_{manager.instance_id}"

            verifier = (
                self.px4_runtime_verifier
                if manager is self.px4_manager
                else PX4RuntimeVerifier(
                    process_manager=manager
                )
            )

            sensor_results[name] = (
                verifier.verify_required_sensors(
                    required_sensors=required_sensors,
                    sample_interval=sample_interval
                )
            )

        checks["px4_sensors"] = {
            "success": (
                set(sensor_results) == set(expected_names)
                and all(
                    result["success"]
                    for result in sensor_results.values()
                )
            ),
            "vehicles": sensor_results
        }

        checks["final_processes"] = {
            "success": self.is_running()
        }

        failed_checks = [
            name
            for name, result in checks.items()
            if not result["success"]
        ]

        success = not failed_checks

        return {
            "success": success,
            "checks": checks,
            "failed_checks": failed_checks,
            "message": (
                "Swarm verification passed."
                if success
                else "Swarm verification failed."
            )
        }

    def validate_swarm_configuration(
        self,
        vehicle_count,
        spacing_m
    ):

        if (
            type(vehicle_count) is not int
            or not 1 <= vehicle_count <= 3
        ):
            raise ValueError(
                "Vehicle count must be between 1 and 3."
            )

        if (
            isinstance(spacing_m, bool)
            or not isinstance(spacing_m, (int, float))
            or not math.isfinite(spacing_m)
            or not 1 <= spacing_m <= 20
        ):
            raise ValueError(
                "Spacing must be between 1 and 20 metres."
            )

        return True


    def get_px4_managers(self):

        return [
            self.px4_manager,
            *self.additional_px4_managers
        ]


    def get_vehicle_names(self):

        return [
            f"x500_{index}"
            for index in range(self.vehicle_count)
        ]


    def wait_for_vehicle(
        self,
        vehicle_name,
        timeout=60
    ):

        deadline = time.monotonic() + timeout

        while True:

            if not self.is_running():

                raise RuntimeError(
                    "Simulator terminated during deployment."
                )

            result = (
                self.runtime_verifier.verify_vehicle_identity(
                    vehicle_name
                )
            )

            if result["success"]:
                return result

            remaining = deadline - time.monotonic()

            if remaining <= 0:

                raise RuntimeError(
                    f"Timed out waiting for {vehicle_name}."
                )

            time.sleep(min(1.0, remaining))
