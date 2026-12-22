
import os
import pytest

from unittest.mock import patch

from simulation.gazebo.environment import GazeboEnvironment
from simulation.gazebo.process_manager import GazeboProcessManager
from simulation.px4.process_manager import PX4ProcessManager


@pytest.fixture
def shared_environment(tmp_path):

    configuration = GazeboEnvironment(
        px4_directory=tmp_path
    )

    configuration.build_directory.mkdir(
        parents=True
    )

    configuration.environment_file.write_text(
        'export PX4_GZ_MODELS="/test/models"\n'
        'export PX4_GZ_WORLDS="/test/worlds"\n'
        'export GZ_SIM_RESOURCE_PATH="/test/models:/test/worlds"\n'
        'export GZ_SIM_SYSTEM_PLUGIN_PATH="/test/plugins"\n'
        'export GZ_SIM_SERVER_CONFIG_PATH="/test/server.config"\n',
        encoding="utf-8"
    )

    return configuration


@pytest.fixture
def simulation_managers(shared_environment):

    gazebo_manager = GazeboProcessManager(
        partition="experiment_001",
        environment_loader=shared_environment
    )

    px4_manager = PX4ProcessManager(
        px4_directory=shared_environment.px4_directory,
        environment_loader=shared_environment
    )

    return gazebo_manager, px4_manager

def test_managers_share_environment_loader(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    assert gazebo_manager.environment_loader is (
        px4_manager.environment_loader
    )

def test_managers_share_partition(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    gazebo_environment = (
        gazebo_manager.build_environment()
    )

    px4_environment = (
        px4_manager.build_standalone_environment(
            "security_lab",
            gazebo_manager.partition
        )
    )

    assert gazebo_environment["GZ_PARTITION"] == (
        px4_environment["GZ_PARTITION"]
    )

    assert px4_environment["GZ_PARTITION"] == (
        "experiment_001"
    )

def test_managers_share_resource_paths(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    gazebo_environment = (
        gazebo_manager.build_environment()
    )

    px4_environment = (
        px4_manager.build_standalone_environment(
            "security_lab",
            gazebo_manager.partition
        )
    )

    assert gazebo_environment["GZ_SIM_RESOURCE_PATH"] == (
        px4_environment["GZ_SIM_RESOURCE_PATH"]
    )

    assert gazebo_environment["GZ_SIM_RESOURCE_PATH"] == (
        "/test/models:/test/worlds"
    )

def test_managers_share_plugin_paths(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    gazebo_environment = (
        gazebo_manager.build_environment()
    )

    px4_environment = (
        px4_manager.build_standalone_environment(
            "security_lab",
            gazebo_manager.partition
        )
    )

    assert gazebo_environment["GZ_SIM_SYSTEM_PLUGIN_PATH"] == (
        px4_environment["GZ_SIM_SYSTEM_PLUGIN_PATH"]
    )

    assert px4_environment["GZ_SIM_SYSTEM_PLUGIN_PATH"] == (
        "/test/plugins"
    )

def test_managers_share_server_configuration(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    gazebo_environment = (
        gazebo_manager.build_environment()
    )

    px4_environment = (
        px4_manager.build_standalone_environment(
            "security_lab",
            gazebo_manager.partition
        )
    )

    assert gazebo_environment["GZ_SIM_SERVER_CONFIG_PATH"] == (
        px4_environment["GZ_SIM_SERVER_CONFIG_PATH"]
    )

    assert gazebo_environment["GZ_SIM_SERVER_CONFIG_PATH"] == (
        "/test/server.config"
    )

def test_shared_environment_preserves_px4_settings(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    environment = (
        px4_manager.build_standalone_environment(
            "security_lab",
            gazebo_manager.partition
        )
    )

    assert environment["PX4_GZ_STANDALONE"] == "1"

    assert environment["PX4_SYS_AUTOSTART"] == "4001"

    assert environment["PX4_SIM_MODEL"] == "gz_x500"

    assert environment["PX4_GZ_WORLD"] == "security_lab"

def test_shared_environment_isolates_partitions(
    shared_environment
):

    manager_a = GazeboProcessManager(
        environment_loader=shared_environment
    )

    manager_b = GazeboProcessManager(
        environment_loader=shared_environment
    )

    environment_a = manager_a.build_environment()

    environment_b = manager_b.build_environment()

    assert manager_a.partition != manager_b.partition

    assert environment_a["GZ_PARTITION"] != (
        environment_b["GZ_PARTITION"]
    )

def test_shared_configuration_preserves_parent(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    with patch.dict(
        os.environ,
        {
            "GZ_PARTITION": "original_partition",
            "PX4_GZ_WORLD": "original_world"
        }
    ):

        original_environment = os.environ.copy()

        gazebo_manager.build_environment()

        px4_manager.build_standalone_environment(
            "security_lab",
            gazebo_manager.partition
        )

        assert os.environ.copy() == original_environment

def test_shared_configuration_preserves_px4_isolation(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    with patch.dict(
        os.environ,
        {
            "VIRTUAL_ENV": "/test/venv",
            "PATH": "/test/venv/bin:/usr/bin:/bin",
            "PYTHONPATH": "/test/python",
            "PYTHONHOME": "/test/python_home"
        }
    ):

        gazebo_environment = (
            gazebo_manager.build_environment()
        )

        px4_environment = (
            px4_manager.build_standalone_environment(
                "security_lab",
                gazebo_manager.partition
            )
        )

    assert "VIRTUAL_ENV" in gazebo_environment

    assert "VIRTUAL_ENV" not in px4_environment

    assert "PYTHONPATH" not in px4_environment

    assert "PYTHONHOME" not in px4_environment

    assert px4_environment["PATH"] == "/usr/bin:/bin"

def test_shared_environment_independent_dictionaries(
    simulation_managers
):

    gazebo_manager, px4_manager = simulation_managers

    gazebo_environment = (
        gazebo_manager.build_environment()
    )

    px4_environment = (
        px4_manager.build_standalone_environment(
            "security_lab",
            gazebo_manager.partition
        )
    )

    gazebo_environment["GZ_PARTITION"] = "modified"

    assert px4_environment["GZ_PARTITION"] == (
        "experiment_001"
    )

    assert gazebo_manager.partition == "experiment_001"