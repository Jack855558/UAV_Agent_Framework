
import asyncio
import json
import subprocess

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from experiments.run_single_uav_mission import (
    require_success,
    calculate_relative_altitudes,
    collect_observation,
    get_mavsdk_processes,
    save_results
)


def test_require_success_accepts_success():

    require_success(
        {"success": True},
        "Test"
    )


@pytest.mark.parametrize(
    "result",
    [
        {"success": False},
        {},
        {"success": None},
        {"success": 1}
    ]
)
def test_require_success_rejects_failure(result):

    with pytest.raises(
        RuntimeError,
        match="Test failed"
    ):

        require_success(result, "Test")


def test_relative_altitude_no_movement():

    result = calculate_relative_altitudes(
        {"down_m": 0.2},
        {"down_m": 0.2},
        {"z": -0.013},
        {"z": -0.013}
    )

    assert result["px4_relative_altitude_m"] == 0

    assert result["gazebo_relative_altitude_m"] == 0

    assert result["altitude_discrepancy_m"] == 0


def test_relative_altitude_coordinate_conversion():

    result = calculate_relative_altitudes(
        {"down_m": 0.2},
        {"down_m": -4.8},
        {"z": -0.013},
        {"z": 4.987}
    )

    assert result["px4_relative_altitude_m"] == (
        pytest.approx(5.0)
    )

    assert result["gazebo_relative_altitude_m"] == (
        pytest.approx(5.0)
    )

    assert result["altitude_discrepancy_m"] == (
        pytest.approx(0.0)
    )


def test_relative_altitude_discrepancy():

    result = calculate_relative_altitudes(
        {"down_m": 0},
        {"down_m": -5},
        {"z": 0},
        {"z": 4}
    )

    assert result["altitude_discrepancy_m"] == 1


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf")
    ]
)
def test_invalid_altitude_observation(value):

    with pytest.raises(ValueError):

        calculate_relative_altitudes(
            {"down_m": 0},
            {"down_m": value},
            {"z": 0},
            {"z": 5}
        )


def test_collect_observation():

    connection = MagicMock()

    connection.get_local_position = AsyncMock(
        return_value={
            "position": {
                "north_m": 0,
                "east_m": 0,
                "down_m": 0
            },
            "velocity": {
                "north_m_s": 0,
                "east_m_s": 0,
                "down_m_s": 0
            }
        }
    )

    connection.get_flight_state = AsyncMock(
        return_value={
            "armed": False,
            "in_air": False
        }
    )

    gazebo = MagicMock()

    gazebo.get_model_position.return_value = {
        "x": 0,
        "y": 0,
        "z": 0
    }

    result = asyncio.run(
        collect_observation(
            connection,
            gazebo,
            "x500_0"
        )
    )

    assert result["px4_position"]["down_m"] == 0

    assert result["gazebo_position"]["z"] == 0

    assert result["flight_state"]["armed"] is False

    assert result["collection_seconds"] >= 0

    gazebo.get_model_position.assert_called_once_with(
        "x500_0"
    )


def test_no_mavsdk_processes():

    with patch(
        "experiments.run_single_uav_mission.subprocess.run"
    ) as run:

        run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=1,
            stdout="",
            stderr=""
        )

        assert get_mavsdk_processes() == set()


def test_existing_mavsdk_processes():

    with patch(
        "experiments.run_single_uav_mission.subprocess.run"
    ) as run:

        run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="1234\n5678\n",
            stderr=""
        )

        assert get_mavsdk_processes() == {
            1234,
            5678
        }


def test_process_inspection_failure():

    with patch(
        "experiments.run_single_uav_mission.subprocess.run"
    ) as run:

        run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=2,
            stdout="",
            stderr="Controlled error"
        )

        with pytest.raises(
            subprocess.CalledProcessError
        ):

            get_mavsdk_processes()


def test_save_mission_results(
    tmp_path,
    monkeypatch
):

    monkeypatch.chdir(tmp_path)

    results = {
        "experiment": "single_uav_mission",
        "success": True,
        "cleanup_success": True
    }

    path = save_results(results)

    assert path.exists()

    with path.open() as file:

        saved = json.load(file)

    assert saved == results
