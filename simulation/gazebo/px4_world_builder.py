
import xml.etree.ElementTree as ET

from pathlib import Path

from simulation.gazebo.world_builder import GazeboWorldBuilder


class PX4WorldBuilder(GazeboWorldBuilder):

    def __init__(
        self,
        template_path=None,
        output_directory="simulation/worlds"
    ):

        super().__init__(
            output_directory=output_directory
        )

        if template_path is None:

            template_path = (
                Path.home()
                / "PX4-Autopilot"
                / "Tools"
                / "simulation"
                / "gz"
                / "worlds"
                / "default.sdf"
            )

        self.template_path = Path(
            template_path
        ).expanduser().resolve()


    def load_template(self):

        if not self.template_path.is_file():

            raise FileNotFoundError(
                f"PX4 world template not found: "
                f"{self.template_path}"
            )

        try:

            tree = ET.parse(self.template_path)

        except ET.ParseError as error:

            raise ValueError(
                "Invalid PX4 world template XML."
            ) from error

        root = tree.getroot()

        if root.tag != "sdf":

            raise ValueError(
                "Template root must be an SDF element."
            )

        worlds = root.findall("world")

        if len(worlds) != 1:

            raise ValueError(
                "Template must contain exactly one world."
            )

        return tree


    def build_world(self, world_name):

        self.validate_world_name(world_name)

        tree = self.load_template()

        world = tree.getroot().find("world")

        world.set("name", world_name)

        return tree
