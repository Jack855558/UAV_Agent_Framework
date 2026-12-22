import os
import subprocess
import pytest
from simulation.gazebo.process_manager import GazeboProcessManager
from unittest.mock import patch, MagicMock, ANY


def test_gazebo_process_initial_state():

    manager = GazeboProcessManager()

    assert manager.process is None

    assert manager.is_running() is False

def test_gazebo_process_rejects_missing_world(tmp_path):

    manager = GazeboProcessManager()

    world_file = tmp_path / "missing.sdf"

    with pytest.raises(FileNotFoundError):

        manager.start(world_file)

def test_gazebo_process_starts_simulator(tmp_path):

    world_file = tmp_path / "test_world.sdf"

    world_file.touch()

    manager = GazeboProcessManager()

    with patch(
        "simulation.gazebo.process_manager.subprocess.Popen"
    ) as mock_popen:

        mock_process = MagicMock()

        mock_process.pid = 1234

        mock_process.poll.return_value = None

        mock_popen.return_value = mock_process

        pid = manager.start(world_file)

        assert pid == 1234

        assert manager.is_running() is True

        mock_popen.assert_called_once_with(
            [
                "gz",
                "sim",
                "-s",
                "-r",
                str(world_file.resolve())
            ],
            start_new_session=True,
            env=ANY
        )

        environment = mock_popen.call_args.kwargs["env"]

        assert (
            environment["GZ_PARTITION"]
            == manager.partition
        )

def test_gazebo_process_prevents_duplicate_start(tmp_path):

    world_file = tmp_path / "test_world.sdf"

    world_file.touch()

    manager = GazeboProcessManager()

    manager.process = MagicMock()

    manager.process.poll.return_value = None

    with pytest.raises(RuntimeError):

        manager.start(world_file)

def test_gazebo_process_detects_termination():

    manager = GazeboProcessManager()

    manager.process = MagicMock()

    manager.process.poll.return_value = 1

    assert manager.is_running() is False
def test_gazebo_process_stops_simulator():

    manager = GazeboProcessManager()

    mock_process = MagicMock()

    mock_process.pid = 1234

    mock_process.poll.return_value = None

    manager.process = mock_process

    with patch(
        "simulation.gazebo.process_manager.os.killpg"
    ) as mock_kill:

        manager.stop()

        mock_kill.assert_called_once()

        mock_process.wait.assert_called_once_with(
            timeout=10
        )

    assert manager.process is None

    assert manager.is_running() is False

def test_gazebo_default_environment_loader():

    manager = GazeboProcessManager()

    assert manager.environment_loader is None

def test_gazebo_custom_environment_loader():

    loader = MagicMock()

    manager = GazeboProcessManager(
        environment_loader=loader
    )

    assert manager.environment_loader is loader

def test_gazebo_build_default_environment():

    manager = GazeboProcessManager(
        partition="experiment_001"
    )

    environment = manager.build_environment()

    assert environment["GZ_PARTITION"] == (
        "experiment_001"
    )

def test_gazebo_build_environment_preserves_parent():

    manager = GazeboProcessManager(
        partition="experiment_001"
    )

    with patch.dict(
        os.environ,
        {"GZ_PARTITION": "original_partition"}
    ):

        environment = manager.build_environment()

        assert os.environ["GZ_PARTITION"] == (
            "original_partition"
        )

        assert environment["GZ_PARTITION"] == (
            "experiment_001"
        )

def test_gazebo_build_custom_environment():

    loader = MagicMock()

    loader.build_environment.return_value = {
        "GZ_PARTITION": "experiment_001",
        "GZ_SIM_RESOURCE_PATH": "/test/models",
        "GZ_SIM_SYSTEM_PLUGIN_PATH": "/test/plugins"
    }

    manager = GazeboProcessManager(
        partition="experiment_001",
        environment_loader=loader
    )

    environment = manager.build_environment()

    loader.build_environment.assert_called_once_with(
        partition="experiment_001"
    )

    assert environment["GZ_SIM_RESOURCE_PATH"] == (
        "/test/models"
    )

    assert environment["GZ_SIM_SYSTEM_PLUGIN_PATH"] == (
        "/test/plugins"
    )

def test_gazebo_start_with_custom_environment(
    tmp_path
):

    world_file = tmp_path / "security_lab.sdf"

    world_file.write_text("<sdf/>")

    loader = MagicMock()

    expected_environment = {
        "GZ_PARTITION": "experiment_001",
        "GZ_SIM_RESOURCE_PATH": "/test/models",
        "GZ_SIM_SERVER_CONFIG_PATH": "/test/server.config"
    }

    loader.build_environment.return_value = (
        expected_environment
    )

    manager = GazeboProcessManager(
        partition="experiment_001",
        environment_loader=loader
    )

    with patch(
        "simulation.gazebo.process_manager.subprocess.Popen"
    ) as mock_popen:

        manager.start(world_file)

    assert mock_popen.call_args.kwargs["env"] == (
        expected_environment
    )

def test_gazebo_environment_loader_missing_file(
    tmp_path
):

    world_file = tmp_path / "security_lab.sdf"

    world_file.write_text("<sdf/>")

    loader = MagicMock()

    loader.build_environment.side_effect = (
        FileNotFoundError(
            "Gazebo environment file not found."
        )
    )

    manager = GazeboProcessManager(
        environment_loader=loader
    )

    with patch(
        "simulation.gazebo.process_manager.subprocess.Popen"
    ) as mock_popen:

        with pytest.raises(FileNotFoundError):

            manager.start(world_file)

    mock_popen.assert_not_called()

    assert manager.process is None

def test_gazebo_environment_loader_timeout(
    tmp_path
):

    world_file = tmp_path / "security_lab.sdf"

    world_file.write_text("<sdf/>")

    loader = MagicMock()

    loader.build_environment.side_effect = (
        subprocess.TimeoutExpired(
            cmd="bash",
            timeout=10
        )
    )

    manager = GazeboProcessManager(
        environment_loader=loader
    )

    with patch(
        "simulation.gazebo.process_manager.subprocess.Popen"
    ) as mock_popen:

        with pytest.raises(
            subprocess.TimeoutExpired
        ):

            manager.start(world_file)

    mock_popen.assert_not_called()

    assert manager.process is None