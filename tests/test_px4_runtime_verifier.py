
import subprocess
import pytest

from unittest.mock import patch

from simulation.px4.process_manager import PX4ProcessManager
from simulation.px4.runtime_verifier import PX4RuntimeVerifier


@pytest.fixture
def verifier(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    bin_directory = (
        manager.build_directory / "bin"
    )

    bin_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    for module in ["listener", "uorb", "gz_bridge"]:

        executable = (
            bin_directory / f"px4-{module}"
        )

        executable.touch()

    return PX4RuntimeVerifier(
        process_manager=manager
    )


def test_px4_verifier_default_manager():

    verifier = PX4RuntimeVerifier()

    assert isinstance(
        verifier.process_manager,
        PX4ProcessManager
    )


def test_px4_verifier_custom_manager(tmp_path):

    manager = PX4ProcessManager(
        px4_directory=tmp_path
    )

    verifier = PX4RuntimeVerifier(
        process_manager=manager
    )

    assert verifier.process_manager is manager

    assert verifier.build_directory == (
        manager.build_directory
    )

    assert verifier.bin_directory == (
        manager.build_directory / "bin"
    )


def test_px4_verifier_invalid_timeout():

    for timeout in [0, -1]:

        with pytest.raises(
            ValueError,
            match="Command timeout must be positive"
        ):

            PX4RuntimeVerifier(
                command_timeout=timeout
            )


def test_px4_verifier_run_command(verifier):

    completed = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout="timestamp: 12345678\n",
        stderr=""
    )

    with patch(
        "simulation.px4.runtime_verifier.subprocess.run",
        return_value=completed
    ) as mock_run:

        output = verifier.run_command(
            "listener",
            ["sensor_combined", "1"]
        )

    assert output == "timestamp: 12345678\n"

    assert mock_run.call_args.args[0] == [
        str(verifier.bin_directory / "px4-listener"),
        "sensor_combined",
        "1"
    ]

    assert mock_run.call_args.kwargs["cwd"] == (
        verifier.build_directory
    )

    assert mock_run.call_args.kwargs["check"] is True
    assert mock_run.call_args.kwargs["text"] is True
    assert mock_run.call_args.kwargs["capture_output"] is True


def test_px4_verifier_uses_manager_environment(verifier):

    environment = {
        "PATH": "/usr/bin",
        "TEST_VARIABLE": "test_value"
    }

    with patch.object(
        verifier.process_manager,
        "build_environment",
        return_value=environment
    ):

        with patch(
            "simulation.px4.runtime_verifier.subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[],
                returncode=0,
                stdout="",
                stderr=""
            )
        ) as mock_run:

            verifier.run_command(
                "uorb",
                ["status"]
            )

    assert mock_run.call_args.kwargs["env"] == (
        environment
    )


def test_px4_verifier_unsupported_module(verifier):

    with pytest.raises(
        ValueError,
        match="Unsupported PX4 inspection module"
    ):

        verifier.run_command("unsupported")


def test_px4_verifier_invalid_arguments(verifier):

    for arguments in ["status", [123], {}]:

        with pytest.raises(
            ValueError,
            match="Arguments must be"
        ):

            verifier.run_command(
                "listener",
                arguments
            )


def test_px4_verifier_missing_executable(verifier):

    executable = (
        verifier.bin_directory / "px4-listener"
    )

    executable.unlink()

    with patch(
        "simulation.px4.runtime_verifier.subprocess.run"
    ) as mock_run:

        with pytest.raises(FileNotFoundError):

            verifier.run_command("listener")

    mock_run.assert_not_called()


def test_px4_verifier_command_timeout(verifier):

    with patch(
        "simulation.px4.runtime_verifier.subprocess.run",
        side_effect=subprocess.TimeoutExpired(
            cmd="px4-listener",
            timeout=10
        )
    ) as mock_run:

        with pytest.raises(subprocess.TimeoutExpired):

            verifier.run_command("listener")

    assert mock_run.call_args.kwargs["timeout"] == 10


def test_px4_verifier_command_failure(verifier):

    with patch(
        "simulation.px4.runtime_verifier.subprocess.run",
        side_effect=subprocess.CalledProcessError(
            returncode=1,
            cmd="px4-listener"
        )
    ):

        with pytest.raises(
            subprocess.CalledProcessError
        ):

            verifier.run_command("listener")


def test_get_sensor_sample(verifier):

    with patch.object(
        verifier,
        "run_command",
        return_value="timestamp: 12345678"
    ) as mock_command:

        output = verifier.get_sensor_sample(
            "sensor_combined"
        )

    assert output == "timestamp: 12345678"

    mock_command.assert_called_once_with(
        "listener",
        ["sensor_combined", "1"]
    )


def test_get_sensor_sample_invalid_name(verifier):

    for name in [
        "",
        None,
        123,
        "sensor combined",
        "sensor/combined"
    ]:

        with pytest.raises(
            ValueError,
            match="Invalid sensor topic name"
        ):

            verifier.get_sensor_sample(name)


def test_extract_timestamp(verifier):

    output = (
        "TOPIC: sensor_combined\n"
        "    timestamp: 12345678\n"
    )

    assert verifier.extract_timestamp(output) == (
        12345678
    )


def test_extract_timestamp_with_age(verifier):

    output = (
        "timestamp: 12345678 "
        "(0.001 seconds ago)"
    )

    assert verifier.extract_timestamp(output) == (
        12345678
    )


def test_extract_timestamp_exact_field(verifier):

    output = (
        "timestamp_sample: 12345678\n"
        "timestamp: 98765432\n"
    )

    assert verifier.extract_timestamp(output) == (
        98765432
    )

    assert verifier.extract_timestamp(
        "timestamp_sample: 12345678"
    ) is None


def test_extract_timestamp_missing(verifier):

    assert verifier.extract_timestamp(
        "Topic not published."
    ) is None


def test_verify_sensor_available_success(verifier):

    with patch.object(
        verifier,
        "get_sensor_sample",
        return_value="timestamp: 12345678"
    ):

        result = verifier.verify_sensor_available(
            "sensor_combined"
        )

    assert result["success"] is True
    assert result["data_available"] is True
    assert result["timestamp"] == 12345678
    assert result["sensor"] == "sensor_combined"


def test_verify_sensor_available_missing(verifier):

    with patch.object(
        verifier,
        "get_sensor_sample",
        return_value="Topic not published."
    ):

        result = verifier.verify_sensor_available(
            "sensor_combined"
        )

    assert result["success"] is False
    assert result["data_available"] is False
    assert result["timestamp"] is None


def test_verify_sensor_available_zero_timestamp(verifier):

    with patch.object(
        verifier,
        "get_sensor_sample",
        return_value="timestamp: 0"
    ):

        result = verifier.verify_sensor_available(
            "sensor_combined"
        )

    assert result["success"] is False
    assert result["data_available"] is False
    assert result["timestamp"] == 0


def test_verify_sensor_available_query_failure(verifier):

    with patch.object(
        verifier,
        "get_sensor_sample",
        side_effect=OSError(
            "PX4 client unavailable."
        )
    ):

        result = verifier.verify_sensor_available(
            "sensor_combined"
        )

    assert result["success"] is False
    assert result["data_available"] is None
    assert result["timestamp"] is None
    assert result["output"] is None
    assert "query failed" in result["message"]


def make_sensor_sample(timestamp, success=True):

    return {
        "success": success,
        "sensor": "sensor_combined",
        "data_available": success,
        "timestamp": timestamp,
        "output": None,
        "message": "Test sensor sample."
    }


def test_sensor_freshness_success(verifier):

    with patch.object(
        verifier,
        "verify_sensor_available",
        side_effect=[
            make_sensor_sample(1000000),
            make_sensor_sample(2000000)
        ]
    ):

        with patch(
            "simulation.px4.runtime_verifier.time.sleep"
        ):

            result = verifier.verify_sensor_freshness(
                "sensor_combined"
            )

    assert result["success"] is True
    assert result["timestamp_increasing"] is True
    assert result["first_timestamp"] == 1000000
    assert result["second_timestamp"] == 2000000
    assert result["timestamp_delta"] == 1000000


def test_sensor_freshness_unchanged(verifier):

    with patch.object(
        verifier,
        "verify_sensor_available",
        side_effect=[
            make_sensor_sample(1000000),
            make_sensor_sample(1000000)
        ]
    ):

        with patch(
            "simulation.px4.runtime_verifier.time.sleep"
        ):

            result = verifier.verify_sensor_freshness(
                "sensor_combined"
            )

    assert result["success"] is False
    assert result["timestamp_increasing"] is False
    assert result["timestamp_delta"] == 0
    assert result["message"] == (
        "Sensor timestamp unchanged."
    )


def test_sensor_freshness_backwards(verifier):

    with patch.object(
        verifier,
        "verify_sensor_available",
        side_effect=[
            make_sensor_sample(2000000),
            make_sensor_sample(1000000)
        ]
    ):

        with patch(
            "simulation.px4.runtime_verifier.time.sleep"
        ):

            result = verifier.verify_sensor_freshness(
                "sensor_combined"
            )

    assert result["success"] is False
    assert result["timestamp_delta"] == -1000000
    assert result["message"] == (
        "Sensor timestamp moved backwards."
    )


def test_sensor_freshness_first_sample_failure(verifier):

    with patch.object(
        verifier,
        "verify_sensor_available",
        return_value=make_sensor_sample(
            None,
            success=False
        )
    ) as mock_sample:

        with patch(
            "simulation.px4.runtime_verifier.time.sleep"
        ) as mock_sleep:

            result = verifier.verify_sensor_freshness(
                "sensor_combined"
            )

    assert result["success"] is False
    assert result["timestamp_increasing"] is None
    assert result["second_sample"] is None
    assert result["message"] == (
        "First sensor sample unavailable."
    )

    mock_sample.assert_called_once_with(
        "sensor_combined"
    )

    mock_sleep.assert_not_called()


def test_sensor_freshness_second_sample_failure(verifier):

    with patch.object(
        verifier,
        "verify_sensor_available",
        side_effect=[
            make_sensor_sample(1000000),
            make_sensor_sample(None, success=False)
        ]
    ):

        with patch(
            "simulation.px4.runtime_verifier.time.sleep"
        ):

            result = verifier.verify_sensor_freshness(
                "sensor_combined"
            )

    assert result["success"] is False
    assert result["first_timestamp"] == 1000000
    assert result["second_timestamp"] is None
    assert result["timestamp_delta"] is None
    assert result["message"] == (
        "Second sensor sample unavailable."
    )


def test_sensor_freshness_invalid_interval(verifier):

    for interval in [
        0,
        -1,
        None,
        "1",
        True,
        float("inf"),
        float("nan")
    ]:

        with pytest.raises(
            ValueError,
            match="Sample interval must be positive"
        ):

            verifier.verify_sensor_freshness(
                "sensor_combined",
                sample_interval=interval
            )


def test_sensor_freshness_custom_interval(verifier):

    with patch.object(
        verifier,
        "verify_sensor_available",
        side_effect=[
            make_sensor_sample(1000000),
            make_sensor_sample(3000000)
        ]
    ):

        with patch(
            "simulation.px4.runtime_verifier.time.sleep"
        ) as mock_sleep:

            result = verifier.verify_sensor_freshness(
                "sensor_combined",
                sample_interval=2.0
            )

    assert result["success"] is True

    mock_sleep.assert_called_once_with(2.0)


def test_sensor_freshness_queries_twice(verifier):

    with patch.object(
        verifier,
        "verify_sensor_available",
        side_effect=[
            make_sensor_sample(1000000),
            make_sensor_sample(2000000)
        ]
    ) as mock_sample:

        with patch(
            "simulation.px4.runtime_verifier.time.sleep"
        ):

            verifier.verify_sensor_freshness(
                "sensor_combined"
            )

    assert mock_sample.call_count == 2

    for call in mock_sample.call_args_list:

        assert call.args == ("sensor_combined",)


def test_sensor_freshness_preserves_evidence(verifier):

    first = make_sensor_sample(1000000)
    second = make_sensor_sample(2000000)

    with patch.object(
        verifier,
        "verify_sensor_available",
        side_effect=[first, second]
    ):

        with patch(
            "simulation.px4.runtime_verifier.time.sleep"
        ):

            result = verifier.verify_sensor_freshness(
                "sensor_combined"
            )

    assert result["first_sample"] == first
    assert result["second_sample"] == second


def test_verify_required_sensors_default(verifier):

    with patch.object(
        verifier,
        "verify_sensor_freshness",
        return_value={"success": True}
    ) as mock_freshness:

        result = verifier.verify_required_sensors()

    assert result["success"] is True
    assert result["successful_count"] == 6
    assert result["failed_count"] == 0
    assert result["failed_sensors"] == []
    assert mock_freshness.call_count == 6

    assert result["required_sensors"] == [
        "sensor_combined",
        "sensor_accel",
        "sensor_gyro",
        "sensor_mag",
        "sensor_baro",
        "sensor_gnss"
    ]


def test_verify_required_sensors_custom(verifier):

    with patch.object(
        verifier,
        "verify_sensor_freshness",
        return_value={"success": True}
    ) as mock_freshness:

        result = verifier.verify_required_sensors(
            required_sensors=[
                "sensor_accel",
                "sensor_gyro"
            ],
            sample_interval=2.0
        )

    assert result["success"] is True
    assert result["successful_count"] == 2

    assert mock_freshness.call_count == 2

    for call in mock_freshness.call_args_list:

        assert call.kwargs["sample_interval"] == 2.0


def test_verify_required_sensors_partial_failure(verifier):

    with patch.object(
        verifier,
        "verify_sensor_freshness",
        side_effect=[
            {"success": True},
            {"success": False},
            {"success": True}
        ]
    ):

        result = verifier.verify_required_sensors(
            required_sensors=[
                "sensor_accel",
                "sensor_gyro",
                "sensor_mag"
            ]
        )

    assert result["success"] is False
    assert result["successful_count"] == 2
    assert result["failed_count"] == 1
    assert result["failed_sensors"] == [
        "sensor_gyro"
    ]

    assert len(result["results"]) == 3


def test_verify_required_sensors_all_failed(verifier):

    with patch.object(
        verifier,
        "verify_sensor_freshness",
        return_value={"success": False}
    ):

        result = verifier.verify_required_sensors(
            required_sensors=[
                "sensor_accel",
                "sensor_gyro"
            ]
        )

    assert result["success"] is False
    assert result["successful_count"] == 0
    assert result["failed_count"] == 2


def test_verify_required_sensors_invalid(verifier):

    with patch.object(
        verifier,
        "verify_sensor_freshness"
    ) as mock_freshness:

        for sensors in [
            [],
            "sensor_accel",
            [123],
            [""],
            ["sensor accel"],
            ["sensor_accel", "invalid/topic"]
        ]:

            with pytest.raises(ValueError):

                verifier.verify_required_sensors(
                    required_sensors=sensors
                )

    mock_freshness.assert_not_called()


def test_verify_required_sensors_removes_duplicates(verifier):

    with patch.object(
        verifier,
        "verify_sensor_freshness",
        return_value={"success": True}
    ) as mock_freshness:

        result = verifier.verify_required_sensors(
            required_sensors=[
                "sensor_accel",
                "sensor_gyro",
                "sensor_accel"
            ]
        )

    assert result["success"] is True
    assert result["required_sensors"] == [
        "sensor_accel",
        "sensor_gyro"
    ]

    assert result["successful_count"] == 2
    assert mock_freshness.call_count == 2


def test_sensor_query_preserves_error_output(verifier):

    error = subprocess.CalledProcessError(
        returncode=255,
        cmd="px4-listener",
        output="Topic not published.",
        stderr="Sensor query failed."
    )

    with patch.object(
        verifier,
        "get_sensor_sample",
        side_effect=error
    ):

        result = verifier.verify_sensor_available(
            "sensor_gps"
        )

    assert result["success"] is False
    assert result["data_available"] is None
    assert result["output"] == "Topic not published."
    assert result["stderr"] == "Sensor query failed."
    assert result["return_code"] == 255


def test_sensor_query_os_error_diagnostics(verifier):

    with patch.object(
        verifier,
        "get_sensor_sample",
        side_effect=OSError("Client unavailable.")
    ):

        result = verifier.verify_sensor_available(
            "sensor_gps"
        )

    assert result["success"] is False
    assert result["output"] is None
    assert result["stderr"] is None
    assert result["return_code"] is None
