
import pytest

from unittest.mock import MagicMock, patch

from agent.tools import Tool
from simulation.coordinator import SimulationCoordinator
from simulation.uav_simulation_tool import UAVSimulationTool


def test_uav_simulation_tool_inherits_tool():

    tool = UAVSimulationTool()

    assert isinstance(tool, Tool)


def test_uav_simulation_tool_name():

    tool = UAVSimulationTool()

    assert tool.name == "create_uav_simulation"


def test_uav_simulation_tool_description():

    tool = UAVSimulationTool()

    assert isinstance(tool.description, str)

    assert "Gazebo" in tool.description

    assert "PX4" in tool.description

    assert "X500" in tool.description


def test_uav_simulation_tool_creates_default_coordinator():

    tool = UAVSimulationTool()

    assert isinstance(
        tool.coordinator,
        SimulationCoordinator
    )


def test_uav_simulation_tool_accepts_custom_coordinator():

    custom_coordinator = MagicMock()

    tool = UAVSimulationTool(
        coordinator=custom_coordinator
    )

    assert tool.coordinator is custom_coordinator

    custom_coordinator.start.assert_not_called()


def test_uav_tool_validates_default_inputs():

    tool = UAVSimulationTool(
        coordinator=MagicMock()
    )

    result = tool.validate_inputs({
        "world_name": "security_lab"
    })

    assert result == {
        "world_name": "security_lab",
        "headless": True,
        "readiness_timeout": 30
    }


def test_uav_tool_validates_custom_inputs():

    tool = UAVSimulationTool(
        coordinator=MagicMock()
    )

    result = tool.validate_inputs({
        "world_name": "research_001",
        "headless": False,
        "readiness_timeout": 60
    })

    assert result == {
        "world_name": "research_001",
        "headless": False,
        "readiness_timeout": 60
    }


def test_uav_tool_rejects_non_dictionary_inputs():

    tool = UAVSimulationTool(
        coordinator=MagicMock()
    )

    for inputs in [None, [], "security_lab", 123]:

        with pytest.raises(ValueError):

            tool.validate_inputs(inputs)


def test_uav_tool_rejects_missing_world_name():

    tool = UAVSimulationTool(
        coordinator=MagicMock()
    )

    with pytest.raises(ValueError):

        tool.validate_inputs({})


def test_uav_tool_rejects_invalid_world_names():

    tool = UAVSimulationTool(
        coordinator=MagicMock()
    )

    invalid_names = [
        "",
        " ",
        "../security_lab",
        "security lab",
        "security-lab",
        None,
        123
    ]

    for name in invalid_names:

        with pytest.raises(ValueError):

            tool.validate_inputs({
                "world_name": name
            })


def test_uav_tool_rejects_invalid_headless():

    tool = UAVSimulationTool(
        coordinator=MagicMock()
    )

    for headless in ["true", "false", 1, 0, None]:

        with pytest.raises(ValueError):

            tool.validate_inputs({
                "world_name": "security_lab",
                "headless": headless
            })


def test_uav_tool_rejects_invalid_timeout():

    tool = UAVSimulationTool(
        coordinator=MagicMock()
    )

    invalid_timeouts = [
        0,
        -1,
        True,
        False,
        "30",
        None,
        float("inf"),
        float("-inf"),
        float("nan"),
        121
    ]

    for timeout in invalid_timeouts:

        with pytest.raises(ValueError):

            tool.validate_inputs({
                "world_name": "security_lab",
                "readiness_timeout": timeout
            })


def test_uav_tool_rejects_unsupported_inputs():

    coordinator = MagicMock()

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    with pytest.raises(
        ValueError,
        match="Unsupported simulation inputs"
    ):

        tool.validate_inputs({
            "world_name": "security_lab",
            "unsupported_parameter": 5
        })


def test_uav_tool_executes_simulation():

    coordinator = MagicMock()

    coordinator.start.return_value = {
        "success": True,
        "world_name": "security_lab",
        "message": "Simulator processes launched."
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.execute({
        "world_name": "security_lab"
    })

    assert result["success"] is True

    assert result["stage"] == "startup"

    assert result["world_name"] == "security_lab"


def test_uav_tool_passes_default_startup_arguments():

    coordinator = MagicMock()

    coordinator.start.return_value = {
        "success": True
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    tool.execute({
        "world_name": "security_lab"
    })

    coordinator.start.assert_called_once_with(
        world_name="security_lab",
        headless=True,
        readiness_timeout=30
    )


def test_uav_tool_passes_custom_startup_arguments():

    coordinator = MagicMock()

    coordinator.start.return_value = {
        "success": True
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    tool.execute({
        "world_name": "research_lab",
        "headless": False,
        "readiness_timeout": 60
    })

    coordinator.start.assert_called_once_with(
        world_name="research_lab",
        headless=False,
        readiness_timeout=60
    )


def test_uav_tool_does_not_launch_invalid_inputs():

    coordinator = MagicMock()

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.execute({
        "world_name": ""
    })

    assert result["success"] is False

    assert result["stage"] == "validation"

    assert result["message"] == (
        "Invalid simulation world name."
    )

    coordinator.start.assert_not_called()


def test_uav_tool_preserves_startup_evidence():

    coordinator = MagicMock()

    coordinator.start.return_value = {
        "success": True,
        "world_name": "security_lab",
        "gazebo_pid": 12345,
        "px4_pid": 12346,
        "readiness": {
            "success": True
        }
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.execute({
        "world_name": "security_lab"
    })

    assert result["gazebo_pid"] == 12345

    assert result["px4_pid"] == 12346

    assert result["readiness"] == {
        "success": True
    }


def test_uav_tool_handles_startup_failure():

    coordinator = MagicMock()

    coordinator.start.side_effect = RuntimeError(
        "Simulator terminated during startup."
    )

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.execute({
        "world_name": "security_lab"
    })

    assert result["success"] is False

    assert result["stage"] == "startup"

    assert result["world_name"] == "security_lab"

    assert result["message"] == (
        "Simulator terminated during startup."
    )


def test_uav_tool_preserves_cleanup_errors():

    coordinator = MagicMock()

    error = RuntimeError("Startup failed.")

    error.add_note(
        "Cleanup error: PX4 cleanup failed."
    )

    coordinator.start.side_effect = error

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.execute({
        "world_name": "security_lab"
    })

    assert result["success"] is False

    assert result["cleanup_errors"] == [
        "Cleanup error: PX4 cleanup failed."
    ]


def test_uav_tool_verification_success():

    coordinator = MagicMock()

    coordinator.verify_simulation.return_value = {
        "success": True,
        "checks": {},
        "failed_checks": [],
        "message": "Simulation verification passed."
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="security_lab"
    )

    assert result["success"] is True

    assert result["stage"] == "verification"

    assert result["failed_checks"] == []


def test_uav_tool_passes_default_verification_arguments():

    coordinator = MagicMock()

    coordinator.verify_simulation.return_value = {
        "success": True
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    tool.verify(
        expected_world="security_lab"
    )

    coordinator.verify_simulation.assert_called_once_with(
        expected_world="security_lab",
        expected_vehicle="x500_0",
        expected_count=1,
        model_type="x500",
        required_topics=None,
        required_sensors=None,
        sample_interval=1.0
    )


def test_uav_tool_passes_custom_verification_arguments():

    coordinator = MagicMock()

    coordinator.verify_simulation.return_value = {
        "success": True
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    required_topics = [
        "/test/sensor/topic"
    ]

    required_sensors = [
        "sensor_accel",
        "sensor_gnss"
    ]

    tool.verify(
        expected_world="research_lab",
        required_topics=required_topics,
        required_sensors=required_sensors,
        sample_interval=2.0
    )

    coordinator.verify_simulation.assert_called_once_with(
        expected_world="research_lab",
        expected_vehicle="x500_0",
        expected_count=1,
        model_type="x500",
        required_topics=required_topics,
        required_sensors=required_sensors,
        sample_interval=2.0
    )


def test_uav_tool_preserves_verification_evidence():

    coordinator = MagicMock()

    evidence = {
        "success": True,
        "checks": {
            "world": {
                "success": True,
                "expected": "security_lab",
                "actual": "security_lab"
            },
            "vehicle_count": {
                "success": True,
                "expected": 1,
                "actual": 1
            }
        },
        "failed_checks": [],
        "message": "Simulation verification passed."
    }

    coordinator.verify_simulation.return_value = (
        evidence
    )

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="security_lab"
    )

    assert result == {
        **evidence,
        "stage": "verification"
    }


def test_uav_tool_reports_world_verification_failure():

    coordinator = MagicMock()

    coordinator.verify_simulation.return_value = {
        "success": False,
        "checks": {
            "world": {
                "success": False,
                "expected": "incorrect_world",
                "actual": None
            }
        },
        "failed_checks": ["world"],
        "message": "Simulation verification failed."
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="incorrect_world"
    )

    assert result["success"] is False

    assert result["stage"] == "verification"

    assert result["failed_checks"] == ["world"]


def test_uav_tool_reports_sensor_verification_failure():

    coordinator = MagicMock()

    coordinator.verify_simulation.return_value = {
        "success": False,
        "checks": {
            "px4_sensors": {
                "success": False,
                "failed_sensors": ["sensor_gnss"]
            }
        },
        "failed_checks": ["px4_sensors"]
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "px4_sensors"
    ]

    assert result["checks"]["px4_sensors"][
        "failed_sensors"
    ] == ["sensor_gnss"]


def test_uav_tool_reports_multiple_verification_failures():

    coordinator = MagicMock()

    coordinator.verify_simulation.return_value = {
        "success": False,
        "checks": {
            "world": {
                "success": False
            },
            "vehicle_count": {
                "success": False
            },
            "px4_sensors": {
                "success": False
            }
        },
        "failed_checks": [
            "world",
            "vehicle_count",
            "px4_sensors"
        ]
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["failed_checks"] == [
        "world",
        "vehicle_count",
        "px4_sensors"
    ]


def test_uav_tool_verification_rejects_invalid_world_names():

    coordinator = MagicMock()

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    invalid_names = [
        "",
        " ",
        None,
        123,
        "../security_lab",
        "security lab"
    ]

    for name in invalid_names:

        result = tool.verify(
            expected_world=name
        )

        assert result["success"] is False

        assert result["stage"] == "verification"

        assert result["message"] == (
            "Invalid expected world name."
        )

    coordinator.verify_simulation.assert_not_called()


def test_uav_tool_handles_verification_value_error():

    coordinator = MagicMock()

    coordinator.verify_simulation.side_effect = ValueError(
        "Invalid sensor topic name."
    )

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["stage"] == "verification"

    assert result["error_type"] == "ValueError"

    assert result["message"] == (
        "Invalid sensor topic name."
    )


def test_uav_tool_handles_verification_runtime_error():

    coordinator = MagicMock()

    coordinator.verify_simulation.side_effect = RuntimeError(
        "Verification unavailable."
    )

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["error_type"] == "RuntimeError"

    assert result["message"] == (
        "Verification unavailable."
    )


def test_uav_tool_handles_verification_os_error():

    coordinator = MagicMock()

    coordinator.verify_simulation.side_effect = OSError(
        "Simulator inspection failed."
    )

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="security_lab"
    )

    assert result["success"] is False

    assert result["error_type"] == "OSError"

    assert result["message"] == (
        "Simulator inspection failed."
    )


def test_uav_tool_verification_does_not_modify_simulation():

    coordinator = MagicMock()

    coordinator.verify_simulation.return_value = {
        "success": False,
        "failed_checks": ["vehicle_count"]
    }

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    result = tool.verify(
        expected_world="security_lab"
    )

    assert result["success"] is False

    coordinator.start.assert_not_called()

    coordinator.stop.assert_not_called()


def test_uav_tool_reports_running_simulation():

    coordinator = MagicMock()

    coordinator.is_running.return_value = True

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    assert tool.is_running() is True

    coordinator.is_running.assert_called_once_with()


def test_uav_tool_reports_stopped_simulation():

    coordinator = MagicMock()

    coordinator.is_running.return_value = False

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    assert tool.is_running() is False


def test_uav_tool_returns_simulation_status():

    coordinator = MagicMock()
    coordinator.vehicle_count = 1

    status = {
        "world_name": "security_lab",
        "running": True,
        "gazebo": {
            "running": True
        },
        "px4": {
            "running": True
        }
    }

    coordinator.get_status.return_value = status

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    assert tool.get_status() == status

def test_uav_tool_stops_simulation():

    coordinator = MagicMock()

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    tool.stop()

    coordinator.stop.assert_called_once_with()


def test_uav_tool_preserves_cleanup_failure():

    coordinator = MagicMock()

    coordinator.stop.side_effect = RuntimeError(
        "PX4 cleanup failed."
    )

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    with pytest.raises(
        RuntimeError,
        match="PX4 cleanup failed."
    ):

        tool.stop()


def test_uav_tool_initialization_success():

    coordinator = MagicMock()

    coordinator.is_running.return_value = True

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    with patch(
        "simulation.uav_simulation_tool.time.monotonic",
        side_effect=[0.0, 0.0, 1.0, 2.0, 2.0]
    ), patch(
        "simulation.uav_simulation_tool.time.sleep"
    ) as mock_sleep:

        result = tool.wait_for_initialization(
            duration=2.0,
            poll_interval=1.0
        )

    assert result["success"] is True

    assert result["stage"] == "initialization"

    assert result["elapsed_seconds"] == 2.0

    assert mock_sleep.call_count == 2

    assert coordinator.is_running.call_count == 3


def test_uav_tool_initialization_rejects_stopped_simulation():

    coordinator = MagicMock()

    coordinator.is_running.return_value = False

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    with patch(
        "simulation.uav_simulation_tool.time.sleep"
    ) as mock_sleep:

        result = tool.wait_for_initialization()

    assert result["success"] is False

    assert result["stage"] == "initialization"

    assert result["message"] == (
        "Simulation terminated during initialization."
    )

    mock_sleep.assert_not_called()


def test_uav_tool_detects_termination_during_initialization():

    coordinator = MagicMock()

    coordinator.is_running.side_effect = [
        True,
        False
    ]

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    with patch(
        "simulation.uav_simulation_tool.time.monotonic",
        side_effect=[0.0, 0.0, 1.0]
    ), patch(
        "simulation.uav_simulation_tool.time.sleep"
    ) as mock_sleep:

        result = tool.wait_for_initialization(
            duration=20.0,
            poll_interval=1.0
        )

    assert result["success"] is False

    assert result["elapsed_seconds"] == 1.0

    mock_sleep.assert_called_once_with(1.0)


def test_uav_tool_rejects_invalid_initialization_duration():

    coordinator = MagicMock()

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    invalid_durations = [
        -1,
        121,
        True,
        None,
        "20",
        float("inf"),
        float("-inf"),
        float("nan")
    ]

    for duration in invalid_durations:

        with pytest.raises(ValueError):

            tool.wait_for_initialization(
                duration=duration
            )

    coordinator.is_running.assert_not_called()


def test_uav_tool_rejects_invalid_polling_interval():

    coordinator = MagicMock()

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    invalid_intervals = [
        0,
        -1,
        121,
        True,
        None,
        "1",
        float("inf"),
        float("-inf"),
        float("nan")
    ]

    for interval in invalid_intervals:

        with pytest.raises(ValueError):

            tool.wait_for_initialization(
                poll_interval=interval
            )

    coordinator.is_running.assert_not_called()


def test_uav_tool_initialization_supports_zero_duration():

    coordinator = MagicMock()

    coordinator.is_running.return_value = True

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    with patch(
        "simulation.uav_simulation_tool.time.sleep"
    ) as mock_sleep:

        result = tool.wait_for_initialization(
            duration=0
        )

    assert result["success"] is True

    coordinator.is_running.assert_called_once_with()

    mock_sleep.assert_not_called()


def test_uav_tool_initialization_limits_final_sleep():

    coordinator = MagicMock()

    coordinator.is_running.return_value = True

    tool = UAVSimulationTool(
        coordinator=coordinator
    )

    with patch(
        "simulation.uav_simulation_tool.time.monotonic",
        side_effect=[0.0, 0.0, 0.5, 0.5]
    ), patch(
        "simulation.uav_simulation_tool.time.sleep"
    ) as mock_sleep:

        result = tool.wait_for_initialization(
            duration=0.5,
            poll_interval=1.0
        )

    assert result["success"] is True

    mock_sleep.assert_called_once_with(0.5)
