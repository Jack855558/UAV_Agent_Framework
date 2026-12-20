from pathlib import Path
import os
import subprocess

class PX4ProcessManager:

    def __init__(
        self,
        px4_directory=None
    ):

        if px4_directory is None:

            px4_directory = (
                Path.home() / "PX4-Autopilot"
            )

        self.px4_directory = (
            Path(px4_directory).expanduser().resolve()
        )

        self.build_directory = (
            self.px4_directory
            / "build"
            / "px4_sitl_default"
        )

        self.executable = (
            self.build_directory
            / "bin"
            / "px4"
        )

        self.process = None

    
    def validate_installation(self):

        if not self.px4_directory.is_dir():

            raise FileNotFoundError(
                f"PX4 directory not found: "
                f"{self.px4_directory}"
            )

        if not self.build_directory.is_dir():

            raise FileNotFoundError(
                f"PX4 SITL build not found: "
                f"{self.build_directory}"
            )

        if not self.executable.is_file():

            raise FileNotFoundError(
                f"PX4 executable not found: "
                f"{self.executable}"
            )

        if not os.access(self.executable, os.X_OK):

            raise PermissionError(
                f"PX4 executable is not executable: "
                f"{self.executable}"
            )

        return True

    def is_running(self):

        return (
            self.process is not None
            and self.process.poll() is None
        )

    def get_exit_code(self):

        if self.process is None:

            return None

        return self.process.poll()


    def get_status(self):

        if self.process is None:

            return {
                "status": "not_started",
                "running": False,
                "pid": None,
                "exit_code": None
            }

        exit_code = self.get_exit_code()

        return {
            "status": (
                "running"
                if exit_code is None
                else "exited"
            ),
            "running": exit_code is None,
            "pid": self.process.pid,
            "exit_code": exit_code
        }


    def start(self, headless=True):

        if self.is_running():

            raise RuntimeError(
                "PX4 is already running."
            )

        self.validate_installation()

        command = [
            "make",
            "px4_sitl",
            "gz_x500"
        ]

        environment = os.environ.copy()

        if headless:

            environment["HEADLESS"] = "1"

        else:

            environment.pop("HEADLESS", None)

        self.process = subprocess.Popen(
            command,
            cwd=self.px4_directory,
            env=environment,
            start_new_session=True,
            stdin=subprocess.DEVNULL
        )

        return self.process.pid

