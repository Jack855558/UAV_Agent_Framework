import signal
import subprocess
import pytest

from unittest.mock import MagicMock, patch, call

from simulation.gazebo.process_manager import (
    GazeboProcessManager
)

def test_default_shutdown_timeouts():

    manager = GazeboProcessManager()

    assert manager.shutdown_timeout == 10

    assert manager.kill_timeout == 5

def test_custom_shutdown_timeouts():

    manager = GazeboProcessManager(
        shutdown_timeout=3,
        kill_timeout=2
    )

    assert manager.shutdown_timeout == 3

    assert manager.kill_timeout == 2

def test_rejects_invalid_shutdown_timeout():

    with pytest.raises(ValueError):

        GazeboProcessManager(
            shutdown_timeout=0
        )

def test_rejects_invalid_kill_timeout():

    with pytest.raises(ValueError):

        GazeboProcessManager(
            kill_timeout=-1
        )

def test_manager_reports_process_exit_code():

    manager = GazeboProcessManager()

    process = MagicMock()

    process.poll.return_value = 1

    manager.process = process

    assert manager.get_exit_code() == 1

def test_manager_forces_termination():

    manager = GazeboProcessManager()

    process = MagicMock()

    process.pid = 12345

    process.poll.return_value = None

    process.wait.side_effect = [
        subprocess.TimeoutExpired(
            cmd="gz",
            timeout=10
        ),
        -9
    ]

    manager.process = process

    with patch(
        "simulation.gazebo.process_manager.os.killpg"
    ) as mock_killpg:

        manager.stop()

    assert mock_killpg.call_args_list == [
        call(12345, signal.SIGTERM),
        call(12345, signal.SIGKILL)
    ]

    assert process.wait.call_args_list == [
        call(timeout=10),
        call(timeout=5)
    ]

    assert manager.process is None

def test_manager_preserves_failed_process():

    manager = GazeboProcessManager()

    process = MagicMock()

    process.pid = 12345

    process.poll.return_value = None

    process.wait.side_effect = [
        subprocess.TimeoutExpired(
            cmd="gz",
            timeout=10
        ),
        subprocess.TimeoutExpired(
            cmd="gz",
            timeout=5
        )
    ]

    manager.process = process

    with patch(
        "simulation.gazebo.process_manager.os.killpg"
    ):

        with pytest.raises(
            RuntimeError,
            match="Gazebo failed to terminate."
        ):

            manager.stop()

    assert manager.process is process

def test_manager_handles_exited_process():

    manager = GazeboProcessManager()

    process = MagicMock()

    process.poll.return_value = 1

    manager.process = process

    with patch(
        "simulation.gazebo.process_manager.os.killpg"
    ) as mock_killpg:

        manager.stop()

    mock_killpg.assert_not_called()

    assert manager.process is None

def test_manager_supports_repeated_cleanup():

    manager = GazeboProcessManager()

    manager.stop()

    manager.stop()

    assert manager.process is None