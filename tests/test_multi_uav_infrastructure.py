
import pytest

from unittest.mock import MagicMock, patch

from simulation.px4.process_manager import PX4ProcessManager
from simulation.px4.runtime_verifier import PX4RuntimeVerifier


def test_default_instance_is_zero():

    manager = PX4ProcessManager()

    assert manager.instance_id == 0
    assert manager.spawn_position is None
    assert manager.working_directory == manager.build_directory


@pytest.mark.parametrize(
    "instance_id",
    [-1, True, 1.5, "1", None]
)
def test_invalid_instance_id(instance_id):

    with pytest.raises(ValueError):
        PX4ProcessManager(instance_id=instance_id)


def test_independent_working_directories():

    first = PX4ProcessManager(instance_id=1)
    second = PX4ProcessManager(instance_id=2)

    assert first.working_directory != second.working_directory

    assert first.working_directory.name == "instance_1"
    assert second.working_directory.name == "instance_2"


@pytest.mark.parametrize(
    "position",
    [
        (1, 2),
        (1, 2, 3, 4),
        ("1", 2, 3),
        (True, 2, 3),
        (float("inf"), 0, 0),
        (float("nan"), 0, 0)
    ]
)
def test_invalid_spawn_position(position):

    with pytest.raises(ValueError):
        PX4ProcessManager(spawn_position=position)


def test_spawn_position_environment():

    manager = PX4ProcessManager(
        instance_id=1,
        spawn_position=(3.048, 0, 0)
    )

    environment = manager.build_standalone_environment(
        world_name="swarm_lab",
        partition="test_partition"
    )

    assert environment["PX4_GZ_MODEL_POSE"] == (
        "3.048,0,0,0,0,0"
    )

    assert environment["PX4_GZ_WORLD"] == "swarm_lab"
    assert environment["PX4_GZ_STANDALONE"] == "1"


def test_default_spawn_position_is_not_set():

    manager = PX4ProcessManager()

    environment = manager.build_standalone_environment(
        world_name="swarm_lab",
        partition="test_partition"
    )

    assert "PX4_GZ_MODEL_POSE" not in environment


def test_multi_instance_startup_command(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path,
        instance_id=2,
        spawn_position=(6, 0, 0)
    )

    manager.validate_installation = MagicMock(
        return_value=True
    )

    process = MagicMock()
    process.pid = 12345

    with patch(
        "simulation.px4.process_manager.subprocess.Popen",
        return_value=process
    ) as popen:

        pid = manager.start_standalone(
            world_name="swarm_lab",
            partition="test_partition"
        )

    command = popen.call_args.args[0]

    assert pid == 12345
    assert command[command.index("-i") + 1] == "2"

    assert command[command.index("-w") + 1] == str(
        manager.working_directory
    )

    assert manager.working_directory.is_dir()

    assert popen.call_args.kwargs["env"][
        "PX4_GZ_MODEL_POSE"
    ] == "6,0,0,0,0,0"


def test_default_startup_command_unchanged():

    manager = PX4ProcessManager()

    manager.validate_installation = MagicMock(
        return_value=True
    )

    process = MagicMock()
    process.pid = 12345

    with patch(
        "simulation.px4.process_manager.subprocess.Popen",
        return_value=process
    ) as popen:

        manager.start_standalone(
            world_name="test_world",
            partition="test_partition"
        )

    assert popen.call_args.args[0] == [
        str(manager.executable),
        "-d"
    ]


@pytest.mark.parametrize("instance_id", [0, 1, 2])
def test_runtime_query_targets_correct_instance(
    tmp_path,
    instance_id
):

    manager = PX4ProcessManager(
        px4_directory=tmp_path,
        instance_id=instance_id
    )

    verifier = PX4RuntimeVerifier(
        process_manager=manager
    )

    verifier.bin_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    executable = verifier.bin_directory / "px4-listener"
    executable.touch()

    response = MagicMock()
    response.stdout = "timestamp: 123456"

    with patch(
        "simulation.px4.runtime_verifier.subprocess.run",
        return_value=response
    ) as run:

        output = verifier.get_sensor_sample(
            "sensor_accel"
        )

    command = run.call_args.args[0]

    expected = [str(executable)]

    if instance_id != 0:
        expected.extend([
            "--instance",
            str(instance_id)
        ])

    expected.extend(["sensor_accel", "1"])

    assert command == expected
    assert output == "timestamp: 123456"
