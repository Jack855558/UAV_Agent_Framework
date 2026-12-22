
import pytest
import xml.etree.ElementTree as ET

from pathlib import Path

from simulation.gazebo.px4_world_builder import PX4WorldBuilder


@pytest.fixture
def world_template(tmp_path):

    template = tmp_path / "default.sdf"

    template.write_text(
        """
        <sdf version="1.9">
            <world name="default">
                <gravity>0 0 -9.8</gravity>
                <physics type="ode">
                    <max_step_size>0.004</max_step_size>
                </physics>
                <model name="ground_plane">
                    <static>true</static>
                </model>
                <light name="sun" type="directional"/>
            </world>
        </sdf>
        """,
        encoding="utf-8"
    )

    return template

def test_px4_default_template_path():

    builder = PX4WorldBuilder()

    expected = (
        Path.home()
        / "PX4-Autopilot"
        / "Tools"
        / "simulation"
        / "gz"
        / "worlds"
        / "default.sdf"
    ).resolve()

    assert builder.template_path == expected

def test_px4_load_template(world_template):

    builder = PX4WorldBuilder(
        template_path=world_template
    )

    tree = builder.load_template()

    assert tree.getroot().tag == "sdf"
    assert tree.getroot().find("world").get(
        "name"
    ) == "default"

def test_px4_missing_template(tmp_path):

    builder = PX4WorldBuilder(
        template_path=tmp_path / "missing.sdf"
    )

    with pytest.raises(
        FileNotFoundError,
        match="PX4 world template not found"
    ):

        builder.load_template()

def test_px4_invalid_template_xml(tmp_path):

    template = tmp_path / "invalid.sdf"

    template.write_text("<sdf><world>")

    builder = PX4WorldBuilder(
        template_path=template
    )

    with pytest.raises(
        ValueError,
        match="Invalid PX4 world template XML"
    ):

        builder.load_template()

def test_px4_invalid_template_root(tmp_path):

    template = tmp_path / "invalid.sdf"

    template.write_text("<invalid/>")

    builder = PX4WorldBuilder(
        template_path=template
    )

    with pytest.raises(
        ValueError,
        match="Template root must be an SDF element"
    ):

        builder.load_template()

def test_px4_template_missing_world(tmp_path):

    template = tmp_path / "invalid.sdf"

    template.write_text('<sdf version="1.9"/>')

    builder = PX4WorldBuilder(
        template_path=template
    )

    with pytest.raises(
        ValueError,
        match="Template must contain exactly one world"
    ):

        builder.load_template()

def test_px4_template_multiple_worlds(tmp_path):

    template = tmp_path / "invalid.sdf"

    template.write_text(
        """
        <sdf version="1.9">
            <world name="first"/>
            <world name="second"/>
        </sdf>
        """
    )

    builder = PX4WorldBuilder(
        template_path=template
    )

    with pytest.raises(
        ValueError,
        match="Template must contain exactly one world"
    ):

        builder.load_template()

def test_px4_build_custom_world(world_template):

    builder = PX4WorldBuilder(
        template_path=world_template
    )

    tree = builder.build_world("security_lab")

    world = tree.getroot().find("world")

    assert world.get("name") == "security_lab"

def test_px4_preserves_world_configuration(
    world_template
):

    builder = PX4WorldBuilder(
        template_path=world_template
    )

    original = ET.parse(world_template)

    generated = builder.build_world("security_lab")

    original_world = original.getroot().find("world")

    generated_world = generated.getroot().find("world")

    original_world.set("name", "security_lab")

    assert ET.tostring(original.getroot()) == (
        ET.tostring(generated.getroot())
    )

def test_px4_rejects_invalid_world_name(
    world_template
):

    builder = PX4WorldBuilder(
        template_path=world_template
    )

    with pytest.raises(ValueError):

        builder.build_world("../invalid")

def test_px4_saves_world(world_template, tmp_path):

    builder = PX4WorldBuilder(
        template_path=world_template,
        output_directory=tmp_path / "worlds"
    )

    output = builder.save_world("security_lab")

    assert output.is_file()

    assert output.name == "security_lab.sdf"

    tree = ET.parse(output)

    assert tree.getroot().find("world").get(
        "name"
    ) == "security_lab"

def test_px4_preserves_original_template(
    world_template
):

    original_content = world_template.read_bytes()

    builder = PX4WorldBuilder(
        template_path=world_template
    )

    builder.build_world("security_lab")

    assert world_template.read_bytes() == (
        original_content
    )