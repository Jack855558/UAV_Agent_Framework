import pytest
import xml.etree.ElementTree as ET

from simulation.gazebo.world_builder import (
    GazeboWorldBuilder
)

def test_gazebo_builder_creates_world_file(tmp_path):

    builder = GazeboWorldBuilder(
        output_directory=tmp_path
    )

    world_file = builder.save_world("research_lab")

    assert world_file.exists()

    assert world_file.name == "research_lab.sdf"

def test_gazebo_builder_creates_sdf_structure(tmp_path):

    builder = GazeboWorldBuilder(
        output_directory=tmp_path
    )

    world_file = builder.save_world("research_lab")

    tree = ET.parse(world_file)

    root = tree.getroot()

    assert root.tag == "sdf"

    assert root.attrib["version"] == "1.9"

    assert root.find("world") is not None

def test_gazebo_builder_preserves_world_name(tmp_path):

    builder = GazeboWorldBuilder(
        output_directory=tmp_path
    )

    world_file = builder.save_world("swarm_test")

    root = ET.parse(world_file).getroot()

    world = root.find("world")

    assert world.attrib["name"] == "swarm_test"

def test_gazebo_builder_sets_gravity(tmp_path):

    builder = GazeboWorldBuilder(
        output_directory=tmp_path
    )

    world_file = builder.save_world("research_lab")

    root = ET.parse(world_file).getroot()

    gravity = root.find("world/gravity")

    assert gravity.text == "0 0 -9.8"

def test_gazebo_builder_rejects_invalid_world_name(tmp_path):

    builder = GazeboWorldBuilder(
        output_directory=tmp_path
    )

    with pytest.raises(ValueError):

        builder.save_world("../invalid_world")

    assert list(tmp_path.iterdir()) == []

    