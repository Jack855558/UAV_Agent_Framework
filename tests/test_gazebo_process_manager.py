import pytest
from unittest.mock import patch, MagicMock, ANY

from simulation.gazebo.process_manager import (
    GazeboProcessManager
)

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

