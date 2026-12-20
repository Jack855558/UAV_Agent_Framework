from pathlib import Path
import os
import subprocess
import signal
import time

class PX4ProcessManager:

    def __init__(
        self,
        px4_directory=None,
        shutdown_timeout=10,
        kill_timeout=5
    ):
        if shutdown_timeout <= 0:

            raise ValueError(
                "Shutdown timeout must be positive."
            )

        if kill_timeout <= 0:

            raise ValueError(
                "Kill timeout must be positive."
            )

        self.shutdown_timeout = shutdown_timeout

        self.kill_timeout = kill_timeout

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


    def build_environment(self):

        environment = os.environ.copy()

        virtual_env = environment.pop(
            "VIRTUAL_ENV",
            None
        )

        if virtual_env:

            virtual_bin = str(
                Path(virtual_env) / "bin"
            )

            path_entries = environment.get(
                "PATH", ""
            ).split(os.pathsep)

            environment["PATH"] = os.pathsep.join(
                entry
                for entry in path_entries
                if entry != virtual_bin
            )

        environment.pop("PYTHONHOME", None)

        environment.pop("PYTHONPATH", None)

        return environment


    def start(self, headless=True):

        if (
            self.is_running()
            or self.is_process_group_running()
        ):

            raise RuntimeError(
                "PX4 is already running."
            )

        self.validate_installation()

        command = [
            "make",
            "px4_sitl",
            "gz_x500"
        ]

        environment = self.build_environment()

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


    def is_process_group_running(self):

        if self.process is None:

            return False

        self.process.poll()

        try:

            os.killpg(
                self.process.pid,
                0
            )

        except ProcessLookupError:

            return False

        return True


    def wait_for_shutdown(self, timeout):

        deadline = (
            time.monotonic() + timeout
        )

        while self.is_process_group_running():

            remaining = (
                deadline - time.monotonic()
            )

            if remaining <= 0:

                return False

            time.sleep(
                min(0.1, remaining)
            )

        return True


    def stop(self):

        if self.process is None:

            return

        if self.is_process_group_running():

            try:

                os.killpg(
                    self.process.pid,
                    signal.SIGTERM
                )

            except ProcessLookupError:

                pass

            if not self.wait_for_shutdown(
                self.shutdown_timeout
            ):

                try:

                    os.killpg(
                        self.process.pid,
                        signal.SIGKILL
                    )

                except ProcessLookupError:

                    pass

                if not self.wait_for_shutdown(
                    self.kill_timeout
                ):

                    raise RuntimeError(
                        "PX4 failed to terminate."
                    )

        self.process = None
