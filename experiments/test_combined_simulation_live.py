
import time
import subprocess

from simulation.gazebo.environment import GazeboEnvironment
from simulation.gazebo.process_manager import GazeboProcessManager
from simulation.gazebo.runtime_verifier import GazeboRuntimeVerifier
from simulation.gazebo.px4_world_builder import PX4WorldBuilder
from simulation.px4.process_manager import PX4ProcessManager


def main():

    world_name = "security_lab"

    configuration = GazeboEnvironment()

    builder = PX4WorldBuilder()

    gazebo_manager = GazeboProcessManager(
        environment_loader=configuration
    )

    px4_manager = PX4ProcessManager(
        px4_directory=configuration.px4_directory,
        environment_loader=configuration
    )

    verifier = GazeboRuntimeVerifier(
        partition=gazebo_manager.partition
    )

    try:

        print("\nValidating PX4 installation...")

        px4_manager.validate_installation()

        print("\nGenerating simulation world...")

        world_file = builder.save_world(
            world_name
        )

        print("World file:", world_file)

        print(
            "Shared partition:",
            gazebo_manager.partition
        )

        print("\nLaunching Gazebo...")

        gazebo_pid = gazebo_manager.start(
            world_file,
            headless=False
        )

        print("Gazebo PID:", gazebo_pid)

        print("\nWaiting for Gazebo readiness...")

        readiness = verifier.wait_for_px4_readiness(
            world_name,
            timeout=30
        )

        print("Readiness:", readiness)

        if not readiness["success"]:

            raise RuntimeError(
                readiness["message"]
            )

        if not gazebo_manager.is_running():

            raise RuntimeError(
                "Gazebo terminated during initialization."
            )

        print("\nLaunching standalone PX4...")

        px4_pid = px4_manager.start_standalone(
            world_name=world_name,
            partition=gazebo_manager.partition
        )

        print("PX4 PID:", px4_pid)

        print("\nWaiting for PX4 initialization...")

        for _ in range(20):

            if not gazebo_manager.is_running():

                raise RuntimeError(
                    "Gazebo terminated unexpectedly."
                )

            if not px4_manager.is_running():

                raise RuntimeError(
                    "PX4 terminated unexpectedly. "
                    f"Exit code: {px4_manager.get_exit_code()}"
                )

            time.sleep(1)

        print("\nGazebo process status:")
        print(gazebo_manager.get_status())

        print("\nPX4 process status:")
        print(px4_manager.get_status())

        print("\nInspecting Gazebo models...")

        result = subprocess.run(
            ["gz", "model", "--list"],
            env=gazebo_manager.build_environment(),
            capture_output=True,
            text=True,
            timeout=10,
            check=True
        )

        print(result.stdout)

        print("\nBoth simulator processes are running.")

        input("\nPress Enter to stop the simulation...")

    finally:

        print("\nStopping PX4...")

        try:

            px4_manager.stop()

        finally:

            print("\nStopping Gazebo...")

            gazebo_manager.stop()

        print("\nFinal PX4 status:")
        print(px4_manager.get_status())

        print("\nFinal Gazebo status:")
        print(gazebo_manager.get_status())

        print("\nCleanup complete.")


if __name__ == "__main__":

    main()
