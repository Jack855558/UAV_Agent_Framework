import pytest
from pathlib import Path
import os
import signal
from unittest.mock import patch, MagicMock
from simulation.px4.process_manager import (
    PX4ProcessManager
)

def test_px4_default_directory():

    manager = PX4ProcessManager()

    assert manager.px4_directory == (
        Path.home() / "PX4-Autopilot"
    ).resolve()

def test_px4_custom_directory(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    assert manager.px4_directory == tmp_path

def test_px4_executable_path(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    expected_path = (
        tmp_path
        / "build"
        / "px4_sitl_default"
        / "bin"
        / "px4"
    )

    assert manager.executable == expected_path

def test_px4_initial_process_state():

    manager = PX4ProcessManager()

    assert manager.process is None

def test_px4_missing_installation(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path / "missing_px4"
    )

    with pytest.raises(
        FileNotFoundError,
        match="PX4 directory not found"
    ):

        manager.validate_installation()

def test_px4_missing_build(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    with pytest.raises(
        FileNotFoundError,
        match="PX4 SITL build not found"
    ):

        manager.validate_installation()

def test_px4_missing_executable(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    manager.build_directory.mkdir(
        parents=True
    )

    with pytest.raises(
        FileNotFoundError,
        match="PX4 executable not found"
    ):

        manager.validate_installation()

def test_px4_executable_permission(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    manager.executable.parent.mkdir(
        parents=True
    )

    manager.executable.touch()

    manager.executable.chmod(0o644)

    with pytest.raises(
        PermissionError,
        match="PX4 executable is not executable"
    ):

        manager.validate_installation()

def test_px4_valid_installation(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    manager.executable.parent.mkdir(
        parents=True
    )

    manager.executable.touch()

    manager.executable.chmod(0o755)

    assert manager.validate_installation() is True

def test_px4_is_not_running_initially():

    manager = PX4ProcessManager()

    assert manager.is_running() is False

def test_px4_running_process():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.poll.return_value = None

    assert manager.is_running() is True

def test_px4_terminated_process():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.poll.return_value = 0

    assert manager.is_running() is False

def test_px4_get_exit_code():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.poll.return_value = 1

    assert manager.get_exit_code() == 1

def test_px4_exit_code_without_process():

    manager = PX4ProcessManager()

    assert manager.get_exit_code() is None

def test_px4_initial_status():

    manager = PX4ProcessManager()

    assert manager.get_status() == {
        "status": "not_started",
        "running": False,
        "pid": None,
        "exit_code": None
    }

def test_px4_running_status():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.pid = 12345

    manager.process.poll.return_value = None

    assert manager.get_status() == {
        "status": "running",
        "running": True,
        "pid": 12345,
        "exit_code": None
    }

def test_px4_exited_status():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.pid = 12345

    manager.process.poll.return_value = 1

    assert manager.get_status() == {
        "status": "exited",
        "running": False,
        "pid": 12345,
        "exit_code": 1
    }


def test_px4_start_headless(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    mock_process = MagicMock()

    mock_process.pid = 12345

    with patch.object(
        manager,
        "validate_installation",
        return_value=True
    ) as mock_validate:

        with patch(
            "simulation.px4.process_manager.subprocess.Popen",
            return_value=mock_process
        ) as mock_popen:

            pid = manager.start()

    mock_validate.assert_called_once()

    mock_popen.assert_called_once()

    args, kwargs = mock_popen.call_args

    assert args[0] == [
        "make",
        "px4_sitl",
        "gz_x500"
    ]

    assert kwargs["cwd"] == tmp_path

    assert kwargs["env"]["HEADLESS"] == "1"

    assert kwargs["start_new_session"] is True

    assert manager.process is mock_process

    assert pid == 12345

def test_px4_start_graphical(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    with patch.dict(
        os.environ,
        {"HEADLESS": "1"}
    ):

        with patch.object(
            manager,
            "validate_installation",
            return_value=True
        ):

            with patch(
                "simulation.px4.process_manager.subprocess.Popen"
            ) as mock_popen:

                manager.start(headless=False)

    _, kwargs = mock_popen.call_args

    assert "HEADLESS" not in kwargs["env"]

def test_px4_rejects_duplicate_launch():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.poll.return_value = None

    with pytest.raises(
        RuntimeError,
        match="PX4 is already running"
    ):

        manager.start()

def test_px4_start_invalid_installation(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path / "missing_px4"
    )

    with patch(
        "simulation.px4.process_manager.subprocess.Popen"
    ) as mock_popen:

        with pytest.raises(
            FileNotFoundError,
            match="PX4 directory not found"
        ):

            manager.start()

    mock_popen.assert_not_called()

def test_px4_invalid_shutdown_timeout():

    with pytest.raises(
        ValueError,
        match="Shutdown timeout must be positive"
    ):

        PX4ProcessManager(
            shutdown_timeout=0
        )

def test_px4_invalid_kill_timeout():

    with pytest.raises(
        ValueError,
        match="Kill timeout must be positive"
    ):

        PX4ProcessManager(
            kill_timeout=0
        )

def test_px4_no_process_group():

    manager = PX4ProcessManager()

    assert (
        manager.is_process_group_running()
        is False
    )

def test_px4_existing_process_group():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.pid = 12345

    with patch(
        "simulation.px4.process_manager.os.killpg"
    ) as mock_killpg:

        assert (
            manager.is_process_group_running()
            is True
        )

    mock_killpg.assert_called_once_with(
        12345,
        0
    )

def test_px4_terminated_process_group():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.pid = 12345

    with patch(
        "simulation.px4.process_manager.os.killpg",
        side_effect=ProcessLookupError
    ):

        assert (
            manager.is_process_group_running()
            is False
        )

def test_px4_stop_without_process():

    manager = PX4ProcessManager()

    with patch(
        "simulation.px4.process_manager.os.killpg"
    ) as mock_killpg:

        manager.stop()

    mock_killpg.assert_not_called()

    assert manager.process is None


def test_px4_graceful_shutdown():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.pid = 12345

    with patch.object(
        manager,
        "is_process_group_running",
        return_value=True
    ):

        with patch.object(
            manager,
            "wait_for_shutdown",
            return_value=True
        ) as mock_wait:

            with patch(
                "simulation.px4.process_manager.os.killpg"
            ) as mock_killpg:

                manager.stop()

    mock_killpg.assert_called_once_with(
        12345,
        signal.SIGTERM
    )

    mock_wait.assert_called_once_with(
        manager.shutdown_timeout
    )

    assert manager.process is None


def test_px4_forced_shutdown():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.pid = 12345

    with patch.object(
        manager,
        "is_process_group_running",
        return_value=True
    ):

        with patch.object(
            manager,
            "wait_for_shutdown",
            side_effect=[False, True]
        ):

            with patch(
                "simulation.px4.process_manager.os.killpg"
            ) as mock_killpg:

                manager.stop()

    assert mock_killpg.call_count == 2

    mock_killpg.assert_any_call(
        12345,
        signal.SIGTERM
    )

    mock_killpg.assert_any_call(
        12345,
        signal.SIGKILL
    )

    assert manager.process is None

def test_px4_failed_termination():

    manager = PX4ProcessManager()

    mock_process = MagicMock()

    mock_process.pid = 12345

    manager.process = mock_process

    with patch.object(
        manager,
        "is_process_group_running",
        return_value=True
    ):

        with patch.object(
            manager,
            "wait_for_shutdown",
            return_value=False
        ):

            with patch(
                "simulation.px4.process_manager.os.killpg"
            ):

                with pytest.raises(
                    RuntimeError,
                    match="PX4 failed to terminate"
                ):

                    manager.stop()

    assert manager.process is mock_process

def test_px4_rejects_remaining_process_group():

    manager = PX4ProcessManager()

    manager.process = MagicMock()

    manager.process.poll.return_value = 0

    with patch.object(
        manager,
        "is_process_group_running",
        return_value=True
    ):

        with pytest.raises(
            RuntimeError,
            match="PX4 is already running"
        ):

            manager.start()

def test_px4_wait_for_shutdown_success():

    manager = PX4ProcessManager()

    with patch.object(
        manager,
        "is_process_group_running",
        return_value=False
    ):

        assert manager.wait_for_shutdown(10) is True

def test_px4_wait_for_shutdown_timeout():

    manager = PX4ProcessManager()

    with patch.object(
        manager,
        "is_process_group_running",
        return_value=True
    ):

        with patch(
            "simulation.px4.process_manager.time.monotonic",
            side_effect=[0, 11]
        ):

            assert (
                manager.wait_for_shutdown(10)
                is False
            )

def test_px4_environment_removes_virtual_env():

    manager = PX4ProcessManager()

    with patch.dict(
        os.environ,
        {"VIRTUAL_ENV": "/example/.venv"}
    ):

        environment = manager.build_environment()

    assert "VIRTUAL_ENV" not in environment

def test_px4_environment_removes_virtual_path():

    manager = PX4ProcessManager()

    with patch.dict(
        os.environ,
        {
            "VIRTUAL_ENV": "/example/.venv",
            "PATH": "/example/.venv/bin:/usr/bin:/bin"
        }
    ):

        environment = manager.build_environment()

    assert environment["PATH"] == "/usr/bin:/bin"

def test_px4_preserves_parent_environment():

    manager = PX4ProcessManager()

    with patch.dict(
        os.environ,
        {
            "VIRTUAL_ENV": "/example/.venv",
            "PATH": "/example/.venv/bin:/usr/bin"
        }
    ):

        manager.build_environment()

        assert os.environ["VIRTUAL_ENV"] == (
            "/example/.venv"
        )

        assert os.environ["PATH"] == (
            "/example/.venv/bin:/usr/bin"
        )

def test_px4_environment_removes_python_overrides():

    manager = PX4ProcessManager()

    with patch.dict(
        os.environ,
        {
            "PYTHONHOME": "/example/python",
            "PYTHONPATH": "/example/modules"
        }
    ):

        environment = manager.build_environment()

    assert "PYTHONHOME" not in environment

    assert "PYTHONPATH" not in environment