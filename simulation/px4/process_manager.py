from pathlib import Path
import os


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

