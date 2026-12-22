import os
import signal
import subprocess
from uuid import uuid4

from pathlib import Path


class GazeboProcessManager:

    
    def __init__(
        self,
        partition=None,
        shutdown_timeout=10,
        kill_timeout=5,
        environment_loader=None
    ):

        if shutdown_timeout <= 0:

            raise ValueError(
                "Shutdown timeout must be positive."
            )

        if kill_timeout <= 0:

            raise ValueError(
                "Kill timeout must be positive."
            )

        self.process = None

        self.partition = (
            partition
            if partition is not None
            else f"uav_agent_{uuid4().hex}"
        )

        self.shutdown_timeout = shutdown_timeout

        self.kill_timeout = kill_timeout

        self.environment_loader = environment_loader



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

        if self.environment_loader is not None:

            return self.environment_loader.build_environment(
                partition=self.partition
            )

        environment = os.environ.copy()

        environment["GZ_PARTITION"] = self.partition

        return environment

    
    def start(self, world_file, headless=True):

        if self.is_running():

            raise RuntimeError(
                "Gazebo is already running."
            )

        world_file = Path(world_file).resolve()

        if not world_file.is_file():

            raise FileNotFoundError(
                f"World file not found: {world_file}"
            )

        command = ["gz", "sim"]

        if headless:

            command.append("-s")

        command.extend([
            "-r",
            str(world_file)
        ])

        environment = self.build_environment()

        self.process = subprocess.Popen(
            command,
            start_new_session=True,
            env=environment
        )

        return self.process.pid

    
    def stop(self):

        if self.process is None:

            return

        if self.is_running():

            try:

                os.killpg(
                    self.process.pid,
                    signal.SIGTERM
                )

            except ProcessLookupError:

                pass

            try:

                self.process.wait(
                    timeout=self.shutdown_timeout
                )

            except subprocess.TimeoutExpired:

                try:

                    os.killpg(
                        self.process.pid,
                        signal.SIGKILL
                    )

                except ProcessLookupError:

                    pass

                try:

                    self.process.wait(
                        timeout=self.kill_timeout
                    )

                except subprocess.TimeoutExpired as error:

                    raise RuntimeError(
                        "Gazebo failed to terminate."
                    ) from error

        self.process = None
