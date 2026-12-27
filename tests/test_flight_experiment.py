
import asyncio
import json

from unittest.mock import AsyncMock

from experiments.test_single_uav_flight_live import (
    wait_for_verification,
    save_results
)


def test_immediate_verification_success():

    check = AsyncMock(
        return_value={"success": True}
    )

    result = asyncio.run(
        wait_for_verification(check)
    )

    assert result["success"]
    assert not result["timed_out"]
    assert len(result["observations"]) == 1


def test_verification_eventually_succeeds():

    check = AsyncMock(
        side_effect=[
            {"success": False},
            {"success": False},
            {"success": True}
        ]
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=1.0,
            poll_interval=0.001
        )
    )

    assert result["success"]
    assert len(result["observations"]) == 3


def test_verification_timeout():

    check = AsyncMock(
        return_value={"success": False}
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=0.02,
            poll_interval=0.001
        )
    )

    assert not result["success"]
    assert result["timed_out"]


def test_slow_observation_timeout():

    async def check():

        await asyncio.sleep(1)

        return {"success": True}

    result = asyncio.run(
        wait_for_verification(
            check,
            timeout=0.01
        )
    )

    assert not result["success"]
    assert result["timed_out"]


def test_failed_observations_preserved():

    check = AsyncMock(
        side_effect=[
            {
                "success": False,
                "error_m": 2.0
            },
            {
                "success": True,
                "error_m": 0.1
            }
        ]
    )

    result = asyncio.run(
        wait_for_verification(
            check,
            poll_interval=0.001
        )
    )

    assert (
        result["observations"][0]["result"]["error_m"]
        == 2.0
    )

    assert (
        result["observations"][1]["result"]["error_m"]
        == 0.1
    )


def test_save_experiment_results(
    tmp_path,
    monkeypatch
):

    monkeypatch.chdir(tmp_path)

    results = {
        "experiment": "test",
        "success": True
    }

    path = save_results(results)

    assert path.exists()

    with path.open() as file:

        saved = json.load(file)

    assert saved == results
