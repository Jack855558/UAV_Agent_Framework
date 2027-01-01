
import asyncio
import subprocess

from unittest.mock import AsyncMock, Mock, patch

import pytest

from simulation.gazebo.runtime_verifier import (
    GazeboRuntimeVerifier
)

from simulation.px4.connection import (
    PX4Connection
)


@pytest.fixture
def verifier():

    return GazeboRuntimeVerifier()


@pytest.fixture
def connection():

    return PX4Connection(instance_id=1)


def test_position_first_attempt_success(verifier):

    position = {"x": 5, "y": 0, "z": 0}

    verifier.get_model_position = Mock(
        return_value=position
    )

    errors = []

    result = verifier.get_model_position_with_retry(
        "x500_1",
        retry_delay=0,
        observation_errors=errors
    )

    assert result == position
    assert errors == []

    verifier.get_model_position.assert_called_once_with(
        "x500_1"
    )


def test_position_recovers_missing_observation(verifier):

    position = {"x": 5, "y": 0, "z": 0}

    verifier.get_model_position = Mock(
        side_effect=[
            ValueError("Model position not found."),
            position
        ]
    )

    errors = []

    result = verifier.get_model_position_with_retry(
        "x500_1",
        retry_delay=0,
        observation_errors=errors
    )

    assert result == position
    assert len(errors) == 1
    assert errors[0]["attempt"] == 1
    assert errors[0]["recoverable"] is True


def test_position_recovers_timeout(verifier):

    position = {"x": 5, "y": 0, "z": 0}

    verifier.get_model_position = Mock(
        side_effect=[
            subprocess.TimeoutExpired("gz", 5),
            position
        ]
    )

    result = verifier.get_model_position_with_retry(
        "x500_1",
        retry_delay=0
    )

    assert result == position
    assert verifier.get_model_position.call_count == 2


def test_position_retry_budget_exhausted(verifier):

    verifier.get_model_position = Mock(
        side_effect=ValueError(
            "Model position not found."
        )
    )

    errors = []

    with pytest.raises(ValueError):

        verifier.get_model_position_with_retry(
            "x500_1",
            attempts=3,
            retry_delay=0,
            observation_errors=errors
        )

    assert verifier.get_model_position.call_count == 3
    assert len(errors) == 3


def test_position_invalid_name_not_retried(verifier):

    verifier.get_model_position = Mock(
        side_effect=ValueError("Invalid vehicle name.")
    )

    with pytest.raises(ValueError):

        verifier.get_model_position_with_retry(
            "invalid name",
            retry_delay=0
        )

    assert verifier.get_model_position.call_count == 1


def test_spacing_recovers_missing_position(verifier):

    verifier.get_model_position = Mock(
        side_effect=[
            {"x": 0, "y": 0, "z": 0},
            ValueError("Model position not found."),
            {"x": 5, "y": 0, "z": 0},
            {"x": 10, "y": 0, "z": 0}
        ]
    )

    with patch(
        "simulation.gazebo.runtime_verifier.time.sleep"
    ):

        result = verifier.verify_vehicle_spacing(
            ["x500_0", "x500_1", "x500_2"],
            expected_spacing=5
        )

    assert result["success"] is True
    assert result["observation_error_count"] == 1
    assert len(result["positions"]) == 3


def test_incorrect_spacing_remains_invalid(verifier):

    verifier.get_model_position = Mock(
        side_effect=[
            {"x": 0, "y": 0, "z": 0},
            {"x": 8, "y": 0, "z": 0},
            {"x": 10, "y": 0, "z": 0}
        ]
    )

    result = verifier.verify_vehicle_spacing(
        ["x500_0", "x500_1", "x500_2"],
        expected_spacing=5
    )

    assert result["success"] is False
    assert result["observation_error_count"] == 0
    assert verifier.get_model_position.call_count == 3


def test_spacing_persistent_observation_failure(verifier):

    verifier.get_model_position = Mock(
        side_effect=ValueError(
            "Model position not found."
        )
    )

    with patch(
        "simulation.gazebo.runtime_verifier.time.sleep"
    ):

        result = verifier.verify_vehicle_spacing(
            ["x500_0", "x500_1", "x500_2"],
            expected_spacing=5
        )

    assert result["success"] is False
    assert result["observation_error_count"] == 3


def test_connection_first_attempt_success(connection):

    connection.connect = AsyncMock(
        return_value={"success": True}
    )

    result = asyncio.run(
        connection.connect_with_retry(
            retry_delay=0
        )
    )

    assert result["success"] is True
    assert result["connection_attempts"] == 1
    assert result["recovered"] is False
    assert result["connection_errors"] == []


def test_connection_recovers_timeout(connection):

    connection.connect = AsyncMock(
        side_effect=[
            TimeoutError("Connection timed out."),
            {"success": True}
        ]
    )

    result = asyncio.run(
        connection.connect_with_retry(
            retry_delay=0
        )
    )

    assert result["success"] is True
    assert result["connection_attempts"] == 2
    assert result["recovered"] is True
    assert len(result["connection_errors"]) == 1


def test_connection_recovers_server_exit(connection):

    class MavsdkServerExitedError(RuntimeError):
        pass

    connection.connect = AsyncMock(
        side_effect=[
            MavsdkServerExitedError("Server exited."),
            {"success": True}
        ]
    )

    result = asyncio.run(
        connection.connect_with_retry(
            retry_delay=0
        )
    )

    assert result["success"] is True
    assert result["recovered"] is True
    assert result["connection_attempts"] == 2


def test_connection_retry_budget_exhausted(connection):

    connection.connect = AsyncMock(
        side_effect=TimeoutError("Connection timed out.")
    )

    result = asyncio.run(
        connection.connect_with_retry(
            attempts=3,
            retry_delay=0
        )
    )

    assert result["success"] is False
    assert result["connection_attempts"] == 3
    assert len(result["connection_errors"]) == 3
    assert connection.connect.await_count == 3


def test_connection_nonrecoverable_error(connection):

    connection.connect = AsyncMock(
        side_effect=ValueError("Invalid configuration.")
    )

    result = asyncio.run(
        connection.connect_with_retry(
            retry_delay=0
        )
    )

    assert result["success"] is False
    assert result["connection_attempts"] == 1
    assert connection.connect.await_count == 1


def test_connection_incomplete_cleanup(connection):

    async def failed_connect():

        connection.system = Mock()

        raise TimeoutError("Connection failed.")

    connection.connect = AsyncMock(
        side_effect=failed_connect
    )

    result = asyncio.run(
        connection.connect_with_retry(
            retry_delay=0
        )
    )

    assert result["success"] is False
    assert result["connection_attempts"] == 1
    assert result["message"] == (
        "Connection cleanup incomplete."
    )


def test_connection_preserves_configuration(connection):

    original = (
        connection.vehicle_name,
        connection.instance_id,
        connection.udp_port,
        connection.grpc_port,
        connection.system_address
    )

    connection.connect = AsyncMock(
        side_effect=[
            TimeoutError(),
            {"success": True}
        ]
    )

    result = asyncio.run(
        connection.connect_with_retry(
            retry_delay=0
        )
    )

    assert result["success"] is True

    assert original == (
        connection.vehicle_name,
        connection.instance_id,
        connection.udp_port,
        connection.grpc_port,
        connection.system_address
    )


@pytest.mark.parametrize("attempts", [0, -1, True, 1.5])
def test_invalid_observation_attempts(verifier, attempts):

    with pytest.raises(ValueError):

        verifier.get_model_position_with_retry(
            "x500_1",
            attempts=attempts
        )


@pytest.mark.parametrize("attempts", [0, -1, True, 1.5])
def test_invalid_connection_attempts(connection, attempts):

    with pytest.raises(ValueError):

        asyncio.run(
            connection.connect_with_retry(
                attempts=attempts
            )
        )
