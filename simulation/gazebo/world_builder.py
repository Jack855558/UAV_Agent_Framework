import re
import xml.etree.ElementTree as ET

from pathlib import Path


class GazeboWorldBuilder:

    def __init__(self, output_directory="simulation/worlds"):

        self.output_directory = Path(output_directory)

    def validate_world_name(self, world_name):

        if not isinstance(world_name, str):

            raise ValueError("World name must be a string.")

        if not re.fullmatch(
            r"[A-Za-z0-9_]+",
            world_name
        ):

            raise ValueError("Invalid world name.")

    def build_world(self, world_name):

        self.validate_world_name(world_name)

        sdf = ET.Element(
            "sdf",
            version="1.9"
        )

        world = ET.SubElement(
            sdf,
            "world",
            name=world_name
        )

        gravity = ET.SubElement(
            world,
            "gravity"
        )

        gravity.text = "0 0 -9.8"

        return ET.ElementTree(sdf)

    def save_world(self, world_name):

        tree = self.build_world(world_name)

        self.output_directory.mkdir(
            parents=True,
            exist_ok=True
        )

        output_file = self.output_directory / (
            f"{world_name}.sdf"
        )

        ET.indent(tree, space="    ")

        tree.write(
            output_file,
            encoding="utf-8",
            xml_declaration=True
        )

        return output_file