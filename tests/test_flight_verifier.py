
import math

import pytest

from verification.flight_verifier import FlightVerifier


def position(north=0.0, east=0.0, down=0.0):

    return {
        "north_m": north,
        "east_m": east,
        "down_m": down
    }


def healthy_snapshot():

    return {
        "health": {
            "local_position_ok": True,
            "global_position_ok": True,
            "home_position_ok": True,
            "armable": True
        },
        "flight_state": {
            "armed": False,
            "in_air": False
        }
    }


def test_preflight_success():

    verifier = FlightVerifier()

    result = verifier.verify_preflight(
        healthy_snapshot()
    )

    assert result["success"]
    assert result["failed_checks"] == []


@pytest.mark.parametrize(
    "field",
    [
        "local_position_ok",
        "global_position_ok",
        "home_position_ok",
        "armable"
    ]
)
def test_preflight_unhealthy(field):

    snapshot = healthy_snapshot()

    snapshot["health"][field] = False

    result = FlightVerifier().verify_preflight(
        snapshot
    )

    assert not result["success"]
    assert field in result["failed_checks"]


def test_preflight_rejects_armed_vehicle():

    snapshot = healthy_snapshot()

    snapshot["flight_state"]["armed"] = True

    result = FlightVerifier().verify_preflight(
        snapshot
    )

    assert not result["success"]
    assert "disarmed" in result["failed_checks"]


def test_preflight_rejects_airborne_vehicle():

    snapshot = healthy_snapshot()

    snapshot["flight_state"]["in_air"] = True

    result = FlightVerifier().verify_preflight(
        snapshot
    )

    assert not result["success"]
    assert "on_ground" in result["failed_checks"]


def test_preflight_missing_health_indicator():

    snapshot = healthy_snapshot()

    del snapshot["health"]["armable"]

    result = FlightVerifier().verify_preflight(
        snapshot
    )

    assert not result["success"]


@pytest.mark.parametrize(
    "actual",
    [4.5, 4.8, 5.0, 5.2, 5.5]
)
def test_altitude_within_tolerance(actual):

    result = FlightVerifier().verify_altitude(
        expected_altitude_m=5.0,
        actual_altitude_m=actual,
        tolerance_m=0.5
    )

    assert result["success"]


@pytest.mark.parametrize(
    "actual",
    [0.0, 4.0, 6.0]
)
def test_altitude_outside_tolerance(actual):

    result = FlightVerifier().verify_altitude(
        expected_altitude_m=5.0,
        actual_altitude_m=actual
    )

    assert not result["success"]


@pytest.mark.parametrize(
    "tolerance",
    [
        0,
        -1,
        True,
        "0.5",
        None,
        float("nan"),
        float("inf")
    ]
)
def test_invalid_tolerance(tolerance):

    with pytest.raises(ValueError):

        FlightVerifier().verify_altitude(
            5.0,
            5.0,
            tolerance
        )


@pytest.mark.parametrize(
    "actual",
    [
        True,
        None,
        "5",
        float("nan"),
        float("inf")
    ]
)
def test_invalid_altitude(actual):

    with pytest.raises(ValueError):

        FlightVerifier().verify_altitude(
            5.0,
            actual
        )


def test_zero_position_error():

    error = FlightVerifier.calculate_position_error(
        position(),
        position()
    )

    assert error == 0.0


def test_three_dimensional_position_error():

    error = FlightVerifier.calculate_position_error(
        position(),
        position(1, 2, 2)
    )

    assert error == pytest.approx(3.0)


def test_position_within_tolerance():

    result = FlightVerifier().verify_position(
        position(0, 0, -5),
        position(0.1, 0.1, -5.1)
    )

    assert result["success"]


def test_position_outside_tolerance():

    result = FlightVerifier().verify_position(
        position(0, 0, -5),
        position(1, 1, -5)
    )

    assert not result["success"]


def test_position_boundary():

    result = FlightVerifier().verify_position(
        position(),
        position(0.5, 0, 0),
        tolerance_m=0.5
    )

    assert result["success"]


def test_missing_position_axis():

    with pytest.raises(ValueError):

        FlightVerifier.calculate_position_error(
            position(),
            {"north_m": 0.0}
        )


@pytest.mark.parametrize(
    "value",
    [True, None, "1", float("nan"), float("inf")]
)
def test_invalid_position_value(value):

    with pytest.raises(ValueError):

        FlightVerifier.calculate_position_error(
            position(),
            position(north=value)
        )


def test_stable_hover():

    samples = [
        position(0.1, 0, -5),
        position(0.2, 0, -5),
        position(0.3, 0, -5)
    ]

    result = FlightVerifier().verify_hover(
        position(0, 0, -5),
        samples
    )

    assert result["success"]
    assert result["sample_count"] == 3

    assert result["mean_error_m"] == (
        pytest.approx(0.2)
    )

    assert result["maximum_error_m"] == (
        pytest.approx(0.3)
    )


def test_unstable_hover():

    samples = [
        position(0, 0, -5),
        position(1, 0, -5),
        position(0, 0, -5)
    ]

    result = FlightVerifier().verify_hover(
        position(0, 0, -5),
        samples
    )

    assert not result["success"]


def test_hover_rmse():

    result = FlightVerifier().verify_hover(
        position(),
        [
            position(),
            position(2, 0, 0)
        ],
        tolerance_m=3.0
    )

    assert result["rmse_m"] == pytest.approx(
        math.sqrt(2)
    )


@pytest.mark.parametrize(
    "samples",
    [[], [position()], None, "invalid"]
)
def test_insufficient_hover_samples(samples):

    with pytest.raises(ValueError):

        FlightVerifier().verify_hover(
            position(),
            samples
        )


def test_successful_landing():

    result = FlightVerifier().verify_landing({
        "armed": False,
        "in_air": False
    })

    assert result["success"]


def test_landing_rejects_airborne_vehicle():

    result = FlightVerifier().verify_landing({
        "armed": False,
        "in_air": True
    })

    assert not result["success"]
    assert "on_ground" in result["failed_checks"]


def test_landing_rejects_armed_vehicle():

    result = FlightVerifier().verify_landing({
        "armed": True,
        "in_air": False
    })

    assert not result["success"]
    assert "disarmed" in result["failed_checks"]


def test_landing_missing_telemetry():

    result = FlightVerifier().verify_landing({})

    assert not result["success"]
