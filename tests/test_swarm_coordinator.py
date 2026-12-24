
import pytest

from unittest.mock import MagicMock, patch

from simulation.coordinator import SimulationCoordinator
from simulation.gazebo.runtime_verifier import GazeboRuntimeVerifier


def make_pose(name="x500_1", coordinates="3.0 0.0 -0.013"):

    return (
        "Requesting state for world [test_world]...\n"
        "Model: [49]\n"
        f"  - Name: {name}\n"
        "  - Pose [ XYZ (m) ] [ RPY (rad) ]:\n"
        f"    [{coordinates}]\n"
        "    [0.0 0.0 0.0]\n"
    )


def make_coordinator():

    gazebo = MagicMock()
    gazebo.partition = "test_partition"
    gazebo.process = None
    gazebo.is_running.return_value = True

    px4 = MagicMock()
    px4.instance_id = 0
    px4.process = None
    px4.is_running.return_value = True

    runtime = MagicMock()

    runtime.verify_vehicle_identity.return_value = {
        "success": True
    }

    coordinator = SimulationCoordinator(
        environment_loader=MagicMock(),
        world_builder=MagicMock(),
        gazebo_manager=gazebo,
        px4_manager=px4,
        runtime_verifier=runtime,
        px4_runtime_verifier=MagicMock()
    )

    return coordinator


def test_parse_actual_model_position():

    verifier = GazeboRuntimeVerifier()

    result = verifier.parse_model_position(
        make_pose(),
        "x500_1"
    )

    assert result == {
        "x": 3.0,
        "y": 0.0,
        "z": -0.013
    }


def test_parse_wrong_model_rejected():

    verifier = GazeboRuntimeVerifier()

    with pytest.raises(ValueError):

        verifier.parse_model_position(
            make_pose(),
            "x500_2"
        )


@pytest.mark.parametrize(
    "coordinates",
    ["nan 0 0", "inf 0 0", "3 0", "3 0 0 0"]
)
def test_invalid_position_rejected(coordinates):

    verifier = GazeboRuntimeVerifier()

    with pytest.raises(ValueError):

        verifier.parse_model_position(
            make_pose(coordinates=coordinates),
            "x500_1"
        )


def test_missing_pose_rejected():

    verifier = GazeboRuntimeVerifier()

    with pytest.raises(ValueError):

        verifier.parse_model_position(
            "No model found",
            "x500_1"
        )


def test_position_query_uses_partition():

    verifier = GazeboRuntimeVerifier(
        partition="test_partition"
    )

    response = MagicMock()
    response.stdout = make_pose()

    with patch(
        "simulation.gazebo.runtime_verifier.subprocess.run",
        return_value=response
    ) as run:

        result = verifier.get_model_position("x500_1")

    assert result["x"] == 3.0

    assert run.call_args.args[0] == [
        "gz", "model", "-m", "x500_1", "--pose"
    ]

    assert run.call_args.kwargs["env"][
        "GZ_PARTITION"
    ] == "test_partition"


def make_spacing_verifier(positions):

    verifier = GazeboRuntimeVerifier()

    verifier.get_model_position = MagicMock(
        side_effect=lambda name: positions[name]
    )

    return verifier


def test_correct_three_vehicle_spacing():

    verifier = make_spacing_verifier({
        "x500_0": {"x": 0, "y": 0, "z": 0},
        "x500_1": {"x": 3, "y": 0, "z": 0},
        "x500_2": {"x": 6, "y": 0, "z": 0}
    })

    result = verifier.verify_vehicle_spacing(
        ["x500_0", "x500_1", "x500_2"],
        3
    )

    assert result["success"]
    assert len(result["measurements"]) == 3


def test_incorrect_spacing_rejected():

    verifier = make_spacing_verifier({
        "x500_0": {"x": 0, "y": 0, "z": 0},
        "x500_1": {"x": 5, "y": 0, "z": 0}
    })

    result = verifier.verify_vehicle_spacing(
        ["x500_0", "x500_1"],
        3
    )

    assert not result["success"]
    assert result["measurements"][0]["error_m"] == 2


def test_spacing_within_tolerance():

    verifier = make_spacing_verifier({
        "x500_0": {"x": 0, "y": 0, "z": 0},
        "x500_1": {"x": 3.05, "y": 0, "z": 0}
    })

    assert verifier.verify_vehicle_spacing(
        ["x500_0", "x500_1"],
        3,
        tolerance=0.1
    )["success"]


def test_spacing_uses_both_horizontal_axes():

    verifier = make_spacing_verifier({
        "x500_0": {"x": 0, "y": 0, "z": 0},
        "x500_1": {"x": 3, "y": 4, "z": 0}
    })

    result = verifier.verify_vehicle_spacing(
        ["x500_0", "x500_1"],
        5
    )

    assert result["success"]
    assert result["measurements"][0]["actual_m"] == 5


def test_missing_position_fails_verification():

    verifier = GazeboRuntimeVerifier()

    verifier.get_model_position = MagicMock(
        side_effect=ValueError("Model not found")
    )

    result = verifier.verify_vehicle_spacing(
        ["x500_0", "x500_1"],
        3
    )

    assert not result["success"]


@pytest.mark.parametrize(
    "count",
    [0, 4, True, 2.5, "3"]
)
def test_invalid_swarm_count(count):

    coordinator = make_coordinator()

    with pytest.raises(ValueError):

        coordinator.validate_swarm_configuration(
            count, 3
        )


@pytest.mark.parametrize(
    "spacing",
    [0, -1, 21, True, float("nan")]
)
def test_invalid_swarm_spacing(spacing):

    coordinator = make_coordinator()

    with pytest.raises(ValueError):

        coordinator.validate_swarm_configuration(
            3, spacing
        )


def test_valid_swarm_configuration():

    coordinator = make_coordinator()

    assert coordinator.validate_swarm_configuration(
        3, 3.048
    )


def test_swarm_start_creates_additional_managers():

    coordinator = make_coordinator()

    coordinator.start = MagicMock(
        return_value={
            "success": True,
            "px4_pid": 100
        }
    )

    first = MagicMock()
    first.start_standalone.return_value = 101

    second = MagicMock()
    second.start_standalone.return_value = 102

    with patch(
        "simulation.coordinator.PX4ProcessManager",
        side_effect=[first, second]
    ) as factory:

        result = coordinator.start_swarm(
            "test_world",
            vehicle_count=3,
            spacing_m=3
        )

    assert result["success"]

    assert result["vehicles"] == [
        "x500_0", "x500_1", "x500_2"
    ]

    assert result["px4_pids"] == {
        "x500_0": 100,
        "x500_1": 101,
        "x500_2": 102
    }

    assert len(
        coordinator.additional_px4_managers
    ) == 2

    assert factory.call_args_list[0].kwargs[
        "spawn_position"
    ] == (3, 0, 0)

    assert factory.call_args_list[1].kwargs[
        "spawn_position"
    ] == (6, 0, 0)


def test_stopped_additional_instance_fails_health():

    coordinator = make_coordinator()

    manager = MagicMock()
    manager.is_running.return_value = False

    coordinator.additional_px4_managers = [manager]

    assert not coordinator.is_running()


def test_swarm_cleanup_stops_all_managers():

    coordinator = make_coordinator()

    first = MagicMock()
    second = MagicMock()

    coordinator.additional_px4_managers = [
        first, second
    ]

    coordinator.stop()

    first.stop.assert_called_once()
    second.stop.assert_called_once()

    coordinator.px4_manager.stop.assert_called_once()
    coordinator.gazebo_manager.stop.assert_called_once()

    assert coordinator.additional_px4_managers == []


def test_cleanup_continues_after_instance_error():

    coordinator = make_coordinator()

    first = MagicMock()
    second = MagicMock()

    second.stop.side_effect = RuntimeError(
        "Controlled cleanup failure"
    )

    coordinator.additional_px4_managers = [
        first, second
    ]

    with pytest.raises(RuntimeError):
        coordinator.stop()

    first.stop.assert_called_once()

    coordinator.px4_manager.stop.assert_called_once()
    coordinator.gazebo_manager.stop.assert_called_once()


def test_partial_deployment_failure_cleans_up():

    coordinator = make_coordinator()

    coordinator.start = MagicMock(
        return_value={
            "success": True,
            "px4_pid": 100
        }
    )

    manager = MagicMock()

    manager.start_standalone.side_effect = RuntimeError(
        "Controlled startup failure"
    )

    with patch(
        "simulation.coordinator.PX4ProcessManager",
        return_value=manager
    ):

        with pytest.raises(RuntimeError):

            coordinator.start_swarm(
                "test_world",
                vehicle_count=2
            )

    manager.stop.assert_called_once()

    coordinator.px4_manager.stop.assert_called_once()
    coordinator.gazebo_manager.stop.assert_called_once()


def test_swarm_verification_rejects_stopped_process():

    coordinator = make_coordinator()

    coordinator.px4_manager.is_running.return_value = False

    result = coordinator.verify_swarm(
        "test_world", 3, 3
    )

    assert not result["success"]

    assert result["failed_checks"] == [
        "initial_processes"
    ]


def test_swarm_verification_rejects_wrong_spacing():

    coordinator = make_coordinator()

    coordinator.px4_manager.process = MagicMock(
        pid=100
    )

    runtime = coordinator.runtime_verifier

    runtime.verify_world.return_value = {
        "success": True
    }

    runtime.verify_vehicle_count.return_value = {
        "success": True,
        "vehicles": ["x500_0"]
    }

    runtime.verify_vehicle_spacing.return_value = {
        "success": False
    }

    coordinator.px4_runtime_verifier \
        .verify_required_sensors.return_value = {
            "success": True
        }

    result = coordinator.verify_swarm(
        "test_world", 1, 3
    )

    assert not result["success"]
    assert "spacing" in result["failed_checks"]
