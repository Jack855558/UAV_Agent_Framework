
import pytest

from experiments.run_single_uav_mission import (
    verify_altitude_observation
)


def baseline():

    return {
        "px4_position": {
            "north_m": 0,
            "east_m": 0,
            "down_m": 0.2
        },
        "gazebo_position": {
            "x": 0,
            "y": 0,
            "z": -0.013
        }
    }


def observation(
    px4_altitude=5.0,
    gazebo_altitude=5.0,
    armed=True,
    airborne=True
):

    return {
        "px4_position": {
            "north_m": 0,
            "east_m": 0,
            "down_m": 0.2 - px4_altitude
        },
        "gazebo_position": {
            "x": 0,
            "y": 0,
            "z": -0.013 + gazebo_altitude
        },
        "flight_state": {
            "armed": armed,
            "in_air": airborne
        }
    }


def test_verified_airborne_altitude():

    result = verify_altitude_observation(
        baseline(),
        observation(),
        5.0
    )

    assert result["success"]
    assert result["failed_checks"] == []


@pytest.mark.parametrize(
    "altitude",
    [0, 3, 4, 6, 7]
)
def test_incorrect_px4_altitude(altitude):

    result = verify_altitude_observation(
        baseline(),
        observation(px4_altitude=altitude),
        5.0
    )

    assert not result["success"]
    assert "px4_altitude" in result["failed_checks"]


@pytest.mark.parametrize(
    "altitude",
    [0, 3, 4, 6, 7]
)
def test_incorrect_gazebo_altitude(altitude):

    result = verify_altitude_observation(
        baseline(),
        observation(gazebo_altitude=altitude),
        5.0
    )

    assert not result["success"]
    assert "gazebo_altitude" in result["failed_checks"]


def test_measurement_disagreement():

    result = verify_altitude_observation(
        baseline(),
        observation(
            px4_altitude=4.6,
            gazebo_altitude=5.4
        ),
        5.0
    )

    assert result["checks"]["px4_altitude"]
    assert result["checks"]["gazebo_altitude"]

    assert not result["checks"]["altitude_agreement"]
    assert not result["success"]


def test_measurement_agreement():

    result = verify_altitude_observation(
        baseline(),
        observation(
            px4_altitude=4.9,
            gazebo_altitude=5.1
        ),
        5.0
    )

    assert result["success"]

    assert result["altitudes"][
        "altitude_discrepancy_m"
    ] == pytest.approx(0.2)


def test_disarmed_vehicle_rejected():

    result = verify_altitude_observation(
        baseline(),
        observation(armed=False),
        5.0
    )

    assert not result["success"]
    assert "armed" in result["failed_checks"]


def test_grounded_vehicle_rejected():

    result = verify_altitude_observation(
        baseline(),
        observation(airborne=False),
        5.0
    )

    assert not result["success"]
    assert "airborne" in result["failed_checks"]


def test_matching_but_incorrect_altitudes():

    result = verify_altitude_observation(
        baseline(),
        observation(
            px4_altitude=3.0,
            gazebo_altitude=3.0
        ),
        5.0
    )

    assert result["checks"]["altitude_agreement"]
    assert not result["success"]


def test_missing_flight_state_indicators():

    sample = observation()

    sample["flight_state"] = {}

    result = verify_altitude_observation(
        baseline(),
        sample,
        5.0
    )

    assert not result["success"]
    assert "armed" in result["failed_checks"]
    assert "airborne" in result["failed_checks"]


@pytest.mark.parametrize(
    "tolerance",
    [0, -1, True, None, float("nan")]
)
def test_invalid_ground_truth_tolerance(tolerance):

    with pytest.raises(ValueError):

        verify_altitude_observation(
            baseline(),
            observation(),
            5.0,
            ground_truth_tolerance_m=tolerance
        )


def test_custom_ground_truth_tolerance():

    result = verify_altitude_observation(
        baseline(),
        observation(
            px4_altitude=4.9,
            gazebo_altitude=5.1
        ),
        5.0,
        ground_truth_tolerance_m=0.1
    )

    assert not result["success"]
    assert not result["checks"]["altitude_agreement"]
