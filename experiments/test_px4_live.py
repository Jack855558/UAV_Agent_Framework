
import time

from simulation.px4.process_manager import (
    PX4ProcessManager
)


def main():

    manager = PX4ProcessManager()

    try:

        print("Validating PX4 installation...")

        manager.validate_installation()

        print("Launching PX4 simulation...")

        pid = manager.start(
            headless=False
        )

        print(f"Launcher PID: {pid}")

        print("Waiting for initialization...")

        for _ in range(30):

            time.sleep(1)

            if not manager.is_running():

                print(
                    "Launcher exited unexpectedly."
                )

                break

        print("\nProcess status:")

        print(manager.get_status())

        if manager.is_running():

            input(
                "\nPress Enter to stop "
                "the simulation..."
            )

    finally:

        print("\nStopping PX4 simulation...")

        manager.stop()

        print(manager.get_status())

        print("Cleanup complete.")


if __name__ == "__main__":

    main()
