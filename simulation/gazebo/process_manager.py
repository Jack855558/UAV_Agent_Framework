import os
import signal
import subprocess
from uuid import uuid4

from pathlib import Path


class GazeboProcessManager:

    def __init__(self, partition=None):

        self.process = None

        self.partition = (
            partition
            if partition is not None
            else f"uav_agent_{uuid4().hex}"
        )


    def is_running(self):

        return (
            self.process is not None
            and self.process.poll() is None
        )
    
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

        environment = os.environ.copy()

        environment["GZ_PARTITION"] = self.partition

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

                self.process.wait(timeout=10)

            except subprocess.TimeoutExpired:

                try:

                    os.killpg(
                        self.process.pid,
                        signal.SIGKILL
                    )

                except ProcessLookupError:

                    pass

                self.process.wait(timeout=5)

        self.process = None