
import os
import subprocess
import pytest

from pathlib import Path
from unittest.mock import patch

from simulation.gazebo.environment import GazeboEnvironment


@pytest.fixture
def gazebo_environment(tmp_path):

    configuration = GazeboEnvironment(
        px4_directory=tmp_path
    )

    configuration.build_directory.mkdir(
        parents=True
    )

    configuration.environment_file.write_text(
        'export PX4_GZ_MODELS="/test/models"\n'
        'export GZ_SIM_RESOURCE_PATH="/test/resources"\n'
        'export GZ_SIM_SYSTEM_PLUGIN_PATH="/test/plugins"\n',
        encoding="utf-8"
    )

    return configuration

def test_gazebo_environment_default_directory():

    configuration = GazeboEnvironment()

    assert configuration.px4_directory == (
        Path.home() / "PX4-Autopilot"
    ).resolve()

def test_gazebo_environment_custom_directory(
    tmp_path
):

    configuration = GazeboEnvironment(
        px4_directory=tmp_path
    )

    expected = (
        tmp_path
        / "build"
        / "px4_sitl_default"
        / "gz_env.sh"
    )

    assert configuration.environment_file == expected

def test_gazebo_environment_valid_file(
    gazebo_environment
):

    assert (
        gazebo_environment.validate_environment_file()
        is True
    )

def test_gazebo_environment_missing_file(
    tmp_path
):

    configuration = GazeboEnvironment(
        px4_directory=tmp_path
    )

    with pytest.raises(
        FileNotFoundError,
        match="Gazebo environment file not found"
    ):

        configuration.validate_environment_file()

def test_gazebo_environment_load_variables(
    gazebo_environment
):

    environment = (
        gazebo_environment.load_environment()
    )

    assert environment["PX4_GZ_MODELS"] == (
        "/test/models"
    )

    assert environment["GZ_SIM_RESOURCE_PATH"] == (
        "/test/resources"
    )

    assert environment["GZ_SIM_SYSTEM_PLUGIN_PATH"] == (
        "/test/plugins"
    )

def test_gazebo_environment_sets_partition(
    gazebo_environment
):

    environment = (
        gazebo_environment.build_environment(
            partition="experiment_001"
        )
    )

    assert environment["GZ_PARTITION"] == (
        "experiment_001"
    )

def test_gazebo_environment_invalid_partition(
    gazebo_environment
):

    with pytest.raises(
        ValueError,
        match="Gazebo partition is required"
    ):

        gazebo_environment.build_environment(
            partition=""
        )

def test_gazebo_environment_preserves_parent(
    gazebo_environment
):

    with patch.dict(
        os.environ,
        {"GZ_PARTITION": "original_partition"}
    ):

        environment = (
            gazebo_environment.build_environment(
                partition="experiment_001"
            )
        )

        assert os.environ["GZ_PARTITION"] == (
            "original_partition"
        )

        assert environment["GZ_PARTITION"] == (
            "experiment_001"
        )

def test_gazebo_environment_custom_base(
    gazebo_environment
):

    base_environment = os.environ.copy()

    base_environment["EXPERIMENT_ID"] = "test_001"

    environment = (
        gazebo_environment.load_environment(
            base_environment=base_environment
        )
    )

    assert environment["EXPERIMENT_ID"] == "test_001"

def test_gazebo_environment_script_failure(
    gazebo_environment
):

    gazebo_environment.environment_file.write_text(
        "exit 1\n"
    )

    with pytest.raises(
        subprocess.CalledProcessError
    ):

        gazebo_environment.load_environment()

def test_gazebo_environment_timeout(
    gazebo_environment
):

    with patch(
        "simulation.gazebo.environment.subprocess.run",
        side_effect=subprocess.TimeoutExpired(
            cmd="bash",
            timeout=10
        )
    ):

        with pytest.raises(
            subprocess.TimeoutExpired
        ):

            gazebo_environment.load_environment()

def test_gazebo_environment_complex_values(
    gazebo_environment
):

    gazebo_environment.environment_file.write_text(
        'export TEST_VALUE="hello world=a=b"\n'
    )

    environment = (
        gazebo_environment.load_environment()
    )

    assert environment["TEST_VALUE"] == (
        "hello world=a=b"
    )