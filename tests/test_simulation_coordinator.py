
import pytest

from unittest.mock import MagicMock

from simulation.coordinator import SimulationCoordinator
from simulation.gazebo.environment import GazeboEnvironment
from simulation.gazebo.process_manager import GazeboProcessManager
from simulation.gazebo.px4_world_builder import PX4WorldBuilder
from simulation.gazebo.runtime_verifier import GazeboRuntimeVerifier
from simulation.px4.process_manager import PX4ProcessManager
from simulation.px4.runtime_verifier import PX4RuntimeVerifier


@pytest.fixture
def coordinator():

    gazebo_manager = MagicMock()
    px4_manager = MagicMock()
    world_builder = MagicMock()
    runtime_verifier = MagicMock()
    environment_loader = MagicMock()

    gazebo_manager.partition = "experiment_001"

    gazebo_manager.process = None
    px4_manager.process = None

    gazebo_manager.is_running.return_value = False
    px4_manager.is_running.return_value = False

    return SimulationCoordinator(
        environment_loader=environment_loader,
        world_builder=world_builder,
        gazebo_manager=gazebo_manager,
        px4_manager=px4_manager,
        runtime_verifier=runtime_verifier
    )


def test_coordinator_default_components():

    coordinator = SimulationCoordinator()

    assert isinstance(
        coordinator.environment_loader,
        GazeboEnvironment
    )

    assert isinstance(
        coordinator.world_builder,
        PX4WorldBuilder
    )

    assert isinstance(
        coordinator.gazebo_manager,
        GazeboProcessManager
    )

    assert isinstance(
        coordinator.px4_manager,
        PX4ProcessManager
    )

    assert isinstance(
        coordinator.runtime_verifier,
        GazeboRuntimeVerifier
    )


def test_coordinator_initial_state(coordinator):

    assert coordinator.world_name is None

    assert coordinator.world_file is None

    assert coordinator.is_running() is False


def test_coordinator_shared_configuration():

    coordinator = SimulationCoordinator()

    assert (
        coordinator.gazebo_manager.environment_loader
        is coordinator.environment_loader
    )

    assert (
        coordinator.px4_manager.environment_loader
        is coordinator.environment_loader
    )

    assert (
        coordinator.runtime_verifier.partition
        == coordinator.gazebo_manager.partition
    )


def test_coordinator_custom_dependencies():

    environment_loader = MagicMock()
    world_builder = MagicMock()
    gazebo_manager = MagicMock()
    px4_manager = MagicMock()
    runtime_verifier = MagicMock()

    coordinator = SimulationCoordinator(
        environment_loader=environment_loader,
        world_builder=world_builder,
        gazebo_manager=gazebo_manager,
        px4_manager=px4_manager,
        runtime_verifier=runtime_verifier
    )

    assert coordinator.environment_loader is environment_loader
    assert coordinator.world_builder is world_builder
    assert coordinator.gazebo_manager is gazebo_manager
    assert coordinator.px4_manager is px4_manager
    assert coordinator.runtime_verifier is runtime_verifier


def test_coordinator_both_processes_running(coordinator):

    coordinator.gazebo_manager.is_running.return_value = True

    coordinator.px4_manager.is_running.return_value = True

    assert coordinator.is_running() is True


def test_coordinator_only_gazebo_running(coordinator):

    coordinator.gazebo_manager.is_running.return_value = True

    coordinator.px4_manager.is_running.return_value = False

    assert coordinator.is_running() is False


def test_coordinator_only_px4_running(coordinator):

    coordinator.gazebo_manager.is_running.return_value = False

    coordinator.px4_manager.is_running.return_value = True

    assert coordinator.is_running() is False


def test_coordinator_status(coordinator):

    coordinator.gazebo_manager.get_status.return_value = {
        "running": False
    }

    coordinator.px4_manager.get_status.return_value = {
        "running": False
    }

    status = coordinator.get_status()

    assert status["world_name"] is None

    assert status["world_file"] is None

    assert status["running"] is False

    assert status["partition"] == "experiment_001"

    assert status["gazebo"] == {"running": False}

    assert status["px4"] == {"running": False}


def test_coordinator_stop(coordinator):

    coordinator.world_name = "security_lab"

    coordinator.world_file = "security_lab.sdf"

    coordinator.stop()

    coordinator.px4_manager.stop.assert_called_once()

    coordinator.gazebo_manager.stop.assert_called_once()

    assert coordinator.world_name is None

    assert coordinator.world_file is None


def test_coordinator_successful_start(
    coordinator,
    tmp_path
):

    world_file = tmp_path / "security_lab.sdf"

    coordinator.world_builder.save_world.return_value = (
        world_file
    )

    coordinator.gazebo_manager.start.return_value = 12345

    coordinator.px4_manager.start_standalone.return_value = 12346

    coordinator.runtime_verifier.wait_for_px4_readiness.return_value = {
        "success": True,
        "message": "Ready."
    }

    coordinator.gazebo_manager.is_running.return_value = True

    coordinator.px4_manager.is_running.return_value = True

    result = coordinator.start("security_lab")

    assert result["success"] is True

    assert result["world_name"] == "security_lab"

    assert result["world_file"] == str(world_file)

    assert result["partition"] == "experiment_001"

    assert result["gazebo_pid"] == 12345

    assert result["px4_pid"] == 12346

    coordinator.px4_manager.validate_installation.assert_called_once()

    coordinator.world_builder.save_world.assert_called_once_with(
        "security_lab"
    )

    coordinator.gazebo_manager.start.assert_called_once_with(
        world_file,
        headless=True
    )

    coordinator.runtime_verifier.wait_for_px4_readiness.assert_called_once_with(
        "security_lab",
        timeout=30
    )

    coordinator.px4_manager.start_standalone.assert_called_once_with(
        world_name="security_lab",
        partition="experiment_001"
    )


def prepare_successful_start(coordinator):

    coordinator.world_builder.save_world.return_value = (
        "security_lab.sdf"
    )

    coordinator.gazebo_manager.start.return_value = 12345

    coordinator.px4_manager.start_standalone.return_value = 12346

    coordinator.runtime_verifier.wait_for_px4_readiness.return_value = {
        "success": True,
        "message": "Ready."
    }

    coordinator.gazebo_manager.is_running.return_value = True

    coordinator.px4_manager.is_running.return_value = True


def test_coordinator_rejects_existing_gazebo(coordinator):

    coordinator.gazebo_manager.process = MagicMock()

    with pytest.raises(
        RuntimeError,
        match="Previous simulation must be stopped first"
    ):

        coordinator.start("security_lab")

    coordinator.gazebo_manager.start.assert_not_called()

    coordinator.px4_manager.start_standalone.assert_not_called()

    coordinator.gazebo_manager.stop.assert_not_called()


def test_coordinator_rejects_existing_px4(coordinator):

    coordinator.px4_manager.process = MagicMock()

    with pytest.raises(
        RuntimeError,
        match="Previous simulation must be stopped first"
    ):

        coordinator.start("security_lab")

    coordinator.gazebo_manager.start.assert_not_called()

    coordinator.px4_manager.start_standalone.assert_not_called()

    coordinator.px4_manager.stop.assert_not_called()


def test_coordinator_invalid_readiness_timeout(coordinator):

    with pytest.raises(
        ValueError,
        match="Readiness timeout must be positive"
    ):

        coordinator.start(
            "security_lab",
            readiness_timeout=0
        )

    coordinator.gazebo_manager.start.assert_not_called()

    coordinator.px4_manager.start_standalone.assert_not_called()


def test_coordinator_invalid_px4_installation(coordinator):

    coordinator.px4_manager.validate_installation.side_effect = (
        FileNotFoundError("PX4 executable missing.")
    )

    with pytest.raises(
        FileNotFoundError,
        match="PX4 executable missing"
    ):

        coordinator.start("security_lab")

    coordinator.world_builder.save_world.assert_not_called()

    coordinator.gazebo_manager.start.assert_not_called()

    coordinator.px4_manager.start_standalone.assert_not_called()


def test_coordinator_world_generation_failure(coordinator):

    coordinator.world_builder.save_world.side_effect = (
        ValueError("Invalid world name.")
    )

    with pytest.raises(
        ValueError,
        match="Invalid world name"
    ):

        coordinator.start("invalid_world")

    coordinator.gazebo_manager.start.assert_not_called()

    coordinator.px4_manager.start_standalone.assert_not_called()

    assert coordinator.world_name is None

    assert coordinator.world_file is None


def test_coordinator_gazebo_launch_failure(coordinator):

    prepare_successful_start(coordinator)

    coordinator.gazebo_manager.start.side_effect = (
        OSError("Gazebo launch failed.")
    )

    with pytest.raises(
        OSError,
        match="Gazebo launch failed"
    ):

        coordinator.start("security_lab")

    coordinator.px4_manager.start_standalone.assert_not_called()

    coordinator.gazebo_manager.stop.assert_called_once()

    coordinator.px4_manager.stop.assert_called_once()

    assert coordinator.world_name is None


def test_coordinator_readiness_failure(coordinator):

    prepare_successful_start(coordinator)

    coordinator.runtime_verifier.wait_for_px4_readiness.return_value = {
        "success": False,
        "message": "Required services missing."
    }

    with pytest.raises(
        RuntimeError,
        match="Required services missing"
    ):

        coordinator.start("security_lab")

    coordinator.px4_manager.start_standalone.assert_not_called()

    coordinator.gazebo_manager.stop.assert_called_once()

    coordinator.px4_manager.stop.assert_called_once()


def test_coordinator_gazebo_terminates_during_startup(coordinator):

    prepare_successful_start(coordinator)

    coordinator.gazebo_manager.is_running.return_value = False

    with pytest.raises(
        RuntimeError,
        match="Gazebo terminated during initialization"
    ):

        coordinator.start("security_lab")

    coordinator.px4_manager.start_standalone.assert_not_called()

    coordinator.gazebo_manager.stop.assert_called_once()

    coordinator.px4_manager.stop.assert_called_once()


def test_coordinator_px4_launch_failure(coordinator):

    prepare_successful_start(coordinator)

    coordinator.px4_manager.start_standalone.side_effect = (
        OSError("PX4 launch failed.")
    )

    with pytest.raises(
        OSError,
        match="PX4 launch failed"
    ):

        coordinator.start("security_lab")

    coordinator.gazebo_manager.stop.assert_called_once()

    coordinator.px4_manager.stop.assert_called_once()

    assert coordinator.world_name is None

    assert coordinator.world_file is None


def test_coordinator_px4_terminates_during_startup(coordinator):

    prepare_successful_start(coordinator)

    coordinator.px4_manager.is_running.return_value = False

    with pytest.raises(
        RuntimeError,
        match="Simulator terminated during startup"
    ):

        coordinator.start("security_lab")

    coordinator.gazebo_manager.stop.assert_called_once()

    coordinator.px4_manager.stop.assert_called_once()


def test_coordinator_shutdown_order(coordinator):

    shutdown_order = []

    coordinator.px4_manager.stop.side_effect = (
        lambda: shutdown_order.append("px4")
    )

    coordinator.gazebo_manager.stop.side_effect = (
        lambda: shutdown_order.append("gazebo")
    )

    coordinator.stop()

    assert shutdown_order == [
        "px4",
        "gazebo"
    ]


def test_coordinator_px4_cleanup_failure(coordinator):

    coordinator.world_name = "security_lab"

    coordinator.world_file = "security_lab.sdf"

    coordinator.px4_manager.stop.side_effect = (
        RuntimeError("PX4 failed to terminate.")
    )

    with pytest.raises(
        RuntimeError,
        match="PX4 cleanup failed"
    ):

        coordinator.stop()

    coordinator.gazebo_manager.stop.assert_called_once()

    assert coordinator.world_name == "security_lab"

    assert coordinator.world_file == "security_lab.sdf"


def test_coordinator_both_cleanup_operations_fail(coordinator):

    coordinator.px4_manager.stop.side_effect = (
        RuntimeError("PX4 termination failed.")
    )

    coordinator.gazebo_manager.stop.side_effect = (
        RuntimeError("Gazebo termination failed.")
    )

    with pytest.raises(RuntimeError) as error:

        coordinator.stop()

    assert "PX4 cleanup failed" in str(error.value)

    assert "Gazebo cleanup failed" in str(error.value)

    coordinator.px4_manager.stop.assert_called_once()

    coordinator.gazebo_manager.stop.assert_called_once()


def test_coordinator_preserves_original_startup_error(coordinator):

    prepare_successful_start(coordinator)

    coordinator.px4_manager.start_standalone.side_effect = (
        OSError("Original startup failure.")
    )

    coordinator.gazebo_manager.stop.side_effect = (
        RuntimeError("Cleanup failure.")
    )

    with pytest.raises(
        OSError,
        match="Original startup failure"
    ) as error:

        coordinator.start("security_lab")

    assert any(
        "Cleanup error" in note
        for note in error.value.__notes__
    )


def test_coordinator_keyboard_interrupt_cleanup(coordinator):

    prepare_successful_start(coordinator)

    coordinator.runtime_verifier.wait_for_px4_readiness.side_effect = (
        KeyboardInterrupt()
    )

    with pytest.raises(KeyboardInterrupt):

        coordinator.start("security_lab")

    coordinator.px4_manager.start_standalone.assert_not_called()

    coordinator.px4_manager.stop.assert_called_once()

    coordinator.gazebo_manager.stop.assert_called_once()

    assert coordinator.world_name is None

    assert coordinator.world_file is None


def test_coordinator_repeated_start_stop(coordinator):

    prepare_successful_start(coordinator)

    for world_name in [
        "research_lab",
        "security_lab",
        "swarm_lab"
    ]:

        result = coordinator.start(world_name)

        assert result["success"] is True
        assert coordinator.world_name == world_name

        coordinator.stop()

        assert coordinator.world_name is None
        assert coordinator.world_file is None

    assert coordinator.gazebo_manager.start.call_count == 3

    assert coordinator.px4_manager.start_standalone.call_count == 3

    assert coordinator.gazebo_manager.stop.call_count == 3

    assert coordinator.px4_manager.stop.call_count == 3


def test_coordinator_restart_after_failure(coordinator):

    prepare_successful_start(coordinator)

    coordinator.runtime_verifier.wait_for_px4_readiness.side_effect = [
        {
            "success": False,
            "message": "Services missing."
        },
        {
            "success": True,
            "message": "Ready."
        }
    ]

    with pytest.raises(
        RuntimeError,
        match="Services missing"
    ):

        coordinator.start("failed_world")

    assert coordinator.world_name is None
    assert coordinator.world_file is None

    result = coordinator.start("recovered_world")

    assert result["success"] is True

    assert coordinator.world_name == "recovered_world"

    coordinator.px4_manager.start_standalone.assert_called_once_with(
        world_name="recovered_world",
        partition=coordinator.gazebo_manager.partition
    )

    coordinator.stop()


def test_coordinator_independent_partitions():

    coordinator_a = SimulationCoordinator()

    coordinator_b = SimulationCoordinator()

    assert (
        coordinator_a.gazebo_manager.partition
        != coordinator_b.gazebo_manager.partition
    )

    assert (
        coordinator_a.runtime_verifier.partition
        == coordinator_a.gazebo_manager.partition
    )

    assert (
        coordinator_b.runtime_verifier.partition
        == coordinator_b.gazebo_manager.partition
    )


def test_coordinator_independent_state():

    coordinator_a = SimulationCoordinator()

    coordinator_b = SimulationCoordinator()

    coordinator_a.world_name = "research_lab"

    coordinator_a.world_file = "research_lab.sdf"

    assert coordinator_b.world_name is None

    assert coordinator_b.world_file is None

    assert (
        coordinator_a.gazebo_manager
        is not coordinator_b.gazebo_manager
    )

    assert (
        coordinator_a.px4_manager
        is not coordinator_b.px4_manager
    )


def test_coordinator_repeated_stop(coordinator):

    coordinator.stop()

    coordinator.stop()

    assert coordinator.world_name is None

    assert coordinator.world_file is None

    assert coordinator.gazebo_manager.stop.call_count == 2

    assert coordinator.px4_manager.stop.call_count == 2


def test_coordinator_restart_uses_new_world(coordinator):

    prepare_successful_start(coordinator)

    coordinator.world_builder.save_world.side_effect = [
        "research_lab.sdf",
        "security_lab.sdf"
    ]

    first_result = coordinator.start("research_lab")

    coordinator.stop()

    second_result = coordinator.start("security_lab")

    assert first_result["world_name"] == "research_lab"

    assert first_result["world_file"] == "research_lab.sdf"

    assert second_result["world_name"] == "security_lab"

    assert second_result["world_file"] == "security_lab.sdf"

    assert coordinator.world_name == "security_lab"

    assert coordinator.world_file == "security_lab.sdf"

    coordinator.stop()


def test_coordinator_creates_px4_runtime_verifier():

    coordinator = SimulationCoordinator()

    assert isinstance(
        coordinator.px4_runtime_verifier,
        PX4RuntimeVerifier
    )


def test_coordinator_shares_px4_process_manager():

    coordinator = SimulationCoordinator()

    assert (
        coordinator.px4_runtime_verifier.process_manager
        is coordinator.px4_manager
    )


def test_coordinator_accepts_custom_px4_verifier():

    custom_verifier = MagicMock()

    coordinator = SimulationCoordinator(
        px4_runtime_verifier=custom_verifier
    )

    assert (
        coordinator.px4_runtime_verifier
        is custom_verifier
    )


def test_coordinator_verifier_uses_custom_px4_manager():

    custom_manager = MagicMock()

    coordinator = SimulationCoordinator(
        px4_manager=custom_manager
    )

    assert (
        coordinator.px4_runtime_verifier.process_manager
        is custom_manager
    )


def test_coordinator_keeps_verifiers_separate():

    gazebo_verifier = MagicMock()
    px4_verifier = MagicMock()

    coordinator = SimulationCoordinator(
        runtime_verifier=gazebo_verifier,
        px4_runtime_verifier=px4_verifier
    )

    assert coordinator.runtime_verifier is gazebo_verifier

    assert (
        coordinator.px4_runtime_verifier
        is px4_verifier
    )

    assert (
        coordinator.runtime_verifier
        is not coordinator.px4_runtime_verifier
    )


def make_verification_coordinator():

    gazebo_manager = MagicMock()
    px4_manager = MagicMock()

    gazebo_manager.is_running.return_value = True
    px4_manager.is_running.return_value = True

    gazebo_verifier = MagicMock()
    px4_verifier = MagicMock()

    gazebo_verifier.verify_world.return_value = {
        "success": True
    }

    gazebo_verifier.verify_vehicle_identity.return_value = {
        "success": True
    }

    gazebo_verifier.verify_vehicle_count.return_value = {
        "success": True
    }

    gazebo_verifier.verify_required_topics.return_value = {
        "success": True
    }

    px4_verifier.verify_required_sensors.return_value = {
        "success": True
    }

    return SimulationCoordinator(
        gazebo_manager=gazebo_manager,
        px4_manager=px4_manager,
        runtime_verifier=gazebo_verifier,
        px4_runtime_verifier=px4_verifier
    )


def test_combined_verification_success():

    coordinator = make_verification_coordinator()

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is True
    assert result["failed_checks"] == []
    assert result["message"] == (
        "Simulation verification passed."
    )


def test_combined_verification_contains_all_default_checks():

    coordinator = make_verification_coordinator()

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert set(result["checks"]) == {
        "initial_processes",
        "world",
        "vehicle_identity",
        "vehicle_count",
        "px4_sensors",
        "final_processes"
    }


def test_combined_verification_passes_gazebo_arguments():

    coordinator = make_verification_coordinator()

    coordinator.verify_simulation(
        expected_world="research_lab",
        expected_vehicle="x500_0",
        expected_count=1,
        model_type="x500"
    )

    verifier = coordinator.runtime_verifier

    verifier.verify_world.assert_called_once_with(
        "research_lab"
    )

    verifier.verify_vehicle_identity.assert_called_once_with(
        "x500_0"
    )

    verifier.verify_vehicle_count.assert_called_once_with(
        1,
        model_type="x500"
    )


def test_combined_verification_passes_px4_arguments():

    coordinator = make_verification_coordinator()

    required_sensors = [
        "sensor_accel",
        "sensor_gnss"
    ]

    coordinator.verify_simulation(
        expected_world="security_lab",
        required_sensors=required_sensors,
        sample_interval=2.0
    )

    coordinator.px4_runtime_verifier.verify_required_sensors.assert_called_once_with(
        required_sensors=required_sensors,
        sample_interval=2.0
    )


def test_combined_verification_checks_required_topics():

    coordinator = make_verification_coordinator()

    required_topics = [
        "/test/sensor/topic"
    ]

    result = coordinator.verify_simulation(
        expected_world="security_lab",
        required_topics=required_topics
    )

    coordinator.runtime_verifier.verify_required_topics.assert_called_once_with(
        required_topics
    )

    assert result["success"] is True
    assert "gazebo_topics" in result["checks"]


def test_combined_verification_skips_unspecified_topics():

    coordinator = make_verification_coordinator()

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    coordinator.runtime_verifier.verify_required_topics.assert_not_called()

    assert "gazebo_topics" not in result["checks"]


def test_combined_verification_preserves_evidence():

    coordinator = make_verification_coordinator()

    evidence = {
        "success": True,
        "expected": "security_lab",
        "actual": "security_lab",
        "message": "World verified."
    }

    coordinator.runtime_verifier.verify_world.return_value = (
        evidence
    )

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["checks"]["world"] == evidence


def test_combined_verification_reports_failed_sensor_check():

    coordinator = make_verification_coordinator()

    coordinator.px4_runtime_verifier.verify_required_sensors.return_value = {
        "success": False,
        "failed_sensors": ["sensor_gnss"],
        "message": "Required sensor verification failed."
    }

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "px4_sensors"
    ]

    assert result["checks"]["px4_sensors"]["failed_sensors"] == [
        "sensor_gnss"
    ]


def test_combined_verification_rejects_stopped_gazebo():

    coordinator = make_verification_coordinator()

    coordinator.gazebo_manager.is_running.return_value = False

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "initial_processes"
    ]

    assert result["message"] == (
        "Simulation is not running."
    )


def test_combined_verification_rejects_stopped_px4():

    coordinator = make_verification_coordinator()

    coordinator.px4_manager.is_running.return_value = False

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "initial_processes"
    ]


def test_combined_verification_skips_queries_when_stopped():

    coordinator = make_verification_coordinator()

    coordinator.gazebo_manager.is_running.return_value = False

    result = coordinator.verify_simulation(
        expected_world="security_lab",
        required_topics=["/test/topic"]
    )

    coordinator.runtime_verifier.verify_world.assert_not_called()

    coordinator.runtime_verifier.verify_vehicle_identity.assert_not_called()

    coordinator.runtime_verifier.verify_vehicle_count.assert_not_called()

    coordinator.runtime_verifier.verify_required_topics.assert_not_called()

    coordinator.px4_runtime_verifier.verify_required_sensors.assert_not_called()

    assert set(result["checks"]) == {
        "initial_processes"
    }


def test_combined_verification_detects_wrong_world():

    coordinator = make_verification_coordinator()

    coordinator.runtime_verifier.verify_world.return_value = {
        "success": False,
        "expected": "security_lab",
        "actual": "research_lab",
        "message": "World name mismatch."
    }

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False
    assert result["failed_checks"] == ["world"]

    assert result["checks"]["world"]["expected"] == (
        "security_lab"
    )

    assert result["checks"]["world"]["actual"] == (
        "research_lab"
    )


def test_combined_verification_detects_missing_vehicle():

    coordinator = make_verification_coordinator()

    coordinator.runtime_verifier.verify_vehicle_identity.return_value = {
        "success": False,
        "expected": "x500_0",
        "actual": None,
        "available_models": [],
        "message": "Expected vehicle not found."
    }

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "vehicle_identity"
    ]

    assert result["checks"]["vehicle_identity"]["actual"] is None


def test_combined_verification_detects_wrong_vehicle_count():

    coordinator = make_verification_coordinator()

    coordinator.runtime_verifier.verify_vehicle_count.return_value = {
        "success": False,
        "expected": 1,
        "actual": 0,
        "vehicles": [],
        "message": "Vehicle count mismatch."
    }

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "vehicle_count"
    ]

    assert result["checks"]["vehicle_count"]["actual"] == 0


def test_combined_verification_detects_missing_topics():

    coordinator = make_verification_coordinator()

    missing_topic = "/test/missing_topic"

    coordinator.runtime_verifier.verify_required_topics.return_value = {
        "success": False,
        "required_topics": [missing_topic],
        "available_topics": [],
        "missing_topics": [missing_topic],
        "message": "Required topics missing."
    }

    result = coordinator.verify_simulation(
        expected_world="security_lab",
        required_topics=[missing_topic]
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "gazebo_topics"
    ]

    assert result["checks"]["gazebo_topics"]["missing_topics"] == [
        missing_topic
    ]


def test_combined_verification_detects_multiple_failures():

    coordinator = make_verification_coordinator()

    coordinator.runtime_verifier.verify_world.return_value = {
        "success": False
    }

    coordinator.runtime_verifier.verify_vehicle_count.return_value = {
        "success": False
    }

    coordinator.px4_runtime_verifier.verify_required_sensors.return_value = {
        "success": False,
        "failed_sensors": ["sensor_gnss"]
    }

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "world",
        "vehicle_count",
        "px4_sensors"
    ]

    assert result["checks"]["vehicle_identity"]["success"] is True

    assert result["checks"]["final_processes"]["success"] is True


def test_combined_verification_detects_gazebo_termination():

    coordinator = make_verification_coordinator()

    coordinator.gazebo_manager.is_running.side_effect = [
        True,
        False
    ]

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["checks"]["initial_processes"]["success"] is True

    assert result["checks"]["final_processes"]["success"] is False

    assert result["failed_checks"] == [
        "final_processes"
    ]


def test_combined_verification_detects_px4_termination():

    coordinator = make_verification_coordinator()

    coordinator.px4_manager.is_running.side_effect = [
        True,
        False
    ]

    result = coordinator.verify_simulation(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["checks"]["initial_processes"]["success"] is True

    assert result["checks"]["final_processes"]["success"] is False

    assert result["failed_checks"] == [
        "final_processes"
    ]
