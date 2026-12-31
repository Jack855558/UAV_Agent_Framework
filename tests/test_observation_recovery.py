
import asyncio
import subprocess

import pytest

from unittest.mock import AsyncMock

from simulation.flight.cooperative_mission import (
    wait_for_verification
)


def make_observation_error():

    return subprocess.TimeoutExpired(
        cmd=[
            "gz",
            "model",
            "-m",
            "x500_1",
            "--pose"
        ],
        timeout=5
    )


def test_success_without_observation_errors():

    check = AsyncMock(
        return_value={"success": True}
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=1,
            poll_interval=0
        )
    )

    assert result["success"] is True
    assert result["observation_error_count"] == 0
    assert result["stop_reason"] == "verified"


def test_recovers_from_single_observation_error():

    check = AsyncMock(
        side_effect=[
            make_observation_error(),
            {"success": True}
        ]
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=1,
            poll_interval=0
        )
    )

    assert result["success"] is True
    assert result["observation_error_count"] == 1
    assert check.await_count == 2


def test_recovers_from_multiple_observation_errors():

    check = AsyncMock(
        side_effect=[
            make_observation_error(),
            make_observation_error(),
            {"success": True}
        ]
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=1,
            poll_interval=0,
            max_observation_errors=3
        )
    )

    assert result["success"] is True
    assert result["observation_error_count"] == 2
    assert check.await_count == 3


def test_observation_error_budget_exhausted():

    check = AsyncMock(
        side_effect=make_observation_error()
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=1,
            poll_interval=0,
            max_observation_errors=2
        )
    )

    assert result["success"] is False
    assert result["timed_out"] is False

    assert result["stop_reason"] == (
        "observation_error_budget_exhausted"
    )

    assert result["observation_error_count"] == 3
    assert check.await_count == 3


def test_observation_errors_are_recorded():

    check = AsyncMock(
        side_effect=[
            make_observation_error(),
            {"success": True}
        ]
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=1,
            poll_interval=0
        )
    )

    error = result["observation_errors"][0]

    assert error["error_type"] == "TimeoutExpired"
    assert "timestamp" in error
    assert "x500_1" in error["error"]


def test_recovery_still_requires_valid_measurement():

    check = AsyncMock(
        side_effect=[
            make_observation_error(),
            {"success": False},
            {"success": True}
        ]
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=1,
            poll_interval=0
        )
    )

    assert result["success"] is True
    assert len(result["observations"]) == 2

    assert result["observations"][0][
        "result"
    ]["success"] is False

    assert result["observations"][1][
        "result"
    ]["success"] is True

    assert check.await_count == 3


def test_verification_deadline_is_preserved():

    async def slow_check():

        await asyncio.sleep(1)

        return {"success": True}

    result = asyncio.run(
        wait_for_verification(
            slow_check,
            timeout=0.02,
            poll_interval=0
        )
    )

    assert result["success"] is False
    assert result["timed_out"] is True

    assert result["stop_reason"] == (
        "verification_timeout"
    )


def test_unexpected_errors_are_not_hidden():

    check = AsyncMock(
        side_effect=ValueError(
            "Invalid observation"
        )
    )

    with pytest.raises(
        ValueError,
        match="Invalid observation"
    ):

        asyncio.run(
            wait_for_verification(
                check,
                timeout=1,
                poll_interval=0
            )
        )
