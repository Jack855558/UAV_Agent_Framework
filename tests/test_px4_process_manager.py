import pytest

from pathlib import Path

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

    