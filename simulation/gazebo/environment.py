
import os
import subprocess

from pathlib import Path


class GazeboEnvironment:

    def __init__(self, px4_directory=None):

        if px4_directory is None:

            px4_directory = (
                Path.home() / "PX4-Autopilot"
            )

        self.px4_directory = Path(
            px4_directory
        ).expanduser().resolve()

        self.build_directory = (
            self.px4_directory
            / "build"
            / "px4_sitl_default"
        )

        self.environment_file = (
            self.build_directory
            / "gz_env.sh"
        )


    def validate_environment_file(self):

        if not self.environment_file.is_file():

            raise FileNotFoundError(
                f"Gazebo environment file not found: "
                f"{self.environment_file}"
            )

        return True


    def load_environment(
        self,
        base_environment=None
    ):

        self.validate_environment_file()

        if base_environment is None:

            base_environment = os.environ.copy()

        else:

            base_environment = base_environment.copy()

        result = subprocess.run(
            [
                "bash",
                "-c",
                'source "$1" >&2 && env -0',
                "gazebo_environment",
                str(self.environment_file)
            ],
            cwd=self.build_directory,
            env=base_environment,
            capture_output=True,
            check=True,
            timeout=10
        )

        environment = {}

        for entry in result.stdout.split(b"\0"):

            if not entry:
                continue

            key, value = entry.split(b"=", 1)

            environment[os.fsdecode(key)] = (
                os.fsdecode(value)
            )

        return environment


    def build_environment(
        self,
        partition,
        base_environment=None
    ):

        if (
            not isinstance(partition, str)
            or not partition.strip()
        ):

            raise ValueError(
                "Gazebo partition is required."
            )

        environment = self.load_environment(
            base_environment=base_environment
        )

        environment["GZ_PARTITION"] = partition

        return environment
