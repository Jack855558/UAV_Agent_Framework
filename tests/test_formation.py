
import math

import pytest

from simulation.flight.formation import (
    FormationController
)

from verification.formation_verifier import (
    FormationVerifier
)


def position(north=0, east=0, down=0):

    return {
        "north_m": north,
        "east_m": east,
        "down_m": down
    }


@pytest.fixture
def baselines():

    return {
        f"x500_{index}": {
            "px4_position": position(),
            "gazebo_position": {
                "x": index * 5.0,
                "y": 0.0,
                "z": 0.0
            }
        }
        for index in range(3)
    }


@pytest.fixture
def formation(baselines):

    return FormationController(baselines)


@pytest.fixture
def gazebo_positions():

    return {
        f"x500_{index}": {
            "x": index * 5.0,
            "y": 5.0,
            "z": 5.0
        }
        for index in range(3)
    }


def test_formation_initialization(formation):

    assert formation.leader_name == "x500_1"

    assert len(formation.origins) == 3


def test_expected_formation_offsets(formation):

    offsets = formation.get_formation_offsets()

    assert offsets["x500_0"] == position(east=-5)

    assert offsets["x500_1"] == position()

    assert offsets["x500_2"] == position(east=5)


@pytest.mark.parametrize(
    "index",
    [0, 1, 2]
)
def test_local_to_shared(formation, index):

    result = formation.local_to_shared(
        f"x500_{index}",
        position(north=5, down=-5)
    )

    assert result == position(
        north=5,
        east=index * 5,
        down=-5
    )


@pytest.mark.parametrize(
    "index",
    [0, 1, 2]
)
def test_shared_to_local(formation, index):

    result = formation.shared_to_local(
        f"x500_{index}",
        position(
            north=5,
            east=index * 5,
            down=-5
        )
    )

    assert result == position(
        north=5,
        down=-5
    )


def test_coordinate_round_trip(formation):

    initial = position(3, -2, -5)

    shared = formation.local_to_shared(
        "x500_2",
        initial
    )

    local = formation.shared_to_local(
        "x500_2",
        shared
    )

    assert local == initial


def test_nonzero_local_origin(baselines):

    baselines["x500_0"]["px4_position"] = (
        position(2, 3, 0.2)
    )

    formation = FormationController(baselines)

    shared = formation.local_to_shared(
        "x500_0",
        position(7, 3, -4.8)
    )

    assert shared == pytest.approx(
        position(5, 0, -5)
    )


@pytest.mark.parametrize(
    "follower",
    ["x500_0", "x500_2"]
)
def test_follower_target(formation, follower):

    leader = position(
        north=5,
        east=5,
        down=-5
    )

    result = formation.calculate_follower_target(
        follower,
        leader
    )

    assert result == position(
        north=5,
        down=-5
    )


def test_follower_tracks_leader_movement(formation):

    leader = position(
        north=3,
        east=7,
        down=-5
    )

    result = formation.calculate_follower_target(
        "x500_0",
        leader
    )

    assert result == position(
        north=3,
        east=2,
        down=-5
    )


def test_leader_cannot_follow_itself(formation):

    with pytest.raises(ValueError):

        formation.calculate_follower_target(
            "x500_1",
            position()
        )


def test_unknown_vehicle(formation):

    with pytest.raises(ValueError):

        formation.local_to_shared(
            "unknown",
            position()
        )


def test_missing_leader(baselines):

    with pytest.raises(ValueError):

        FormationController(
            baselines,
            leader_name="unknown"
        )


def test_invalid_baseline_count(baselines):

    del baselines["x500_2"]

    with pytest.raises(ValueError):

        FormationController(baselines)


def test_invalid_baseline_measurement(baselines):

    baselines["x500_0"]["gazebo_position"]["x"] = (
        float("nan")
    )

    with pytest.raises(ValueError):

        FormationController(baselines)


def test_offsets_are_copied(formation):

    offsets = formation.get_formation_offsets()

    offsets["x500_0"]["east_m"] = 999

    assert formation.get_formation_offsets()[
        "x500_0"
    ]["east_m"] == -5


def test_perfect_formation(
    formation,
    gazebo_positions
):

    result = FormationVerifier().evaluate(
        gazebo_positions,
        formation.get_formation_offsets()
    )

    assert result["success"]

    assert result["mean_formation_error_m"] == 0

    assert result["maximum_formation_error_m"] == 0

    assert result["formation_rmse_m"] == 0

    assert result["minimum_separation_m"] == 5


def test_single_follower_deviation(
    formation,
    gazebo_positions
):

    gazebo_positions["x500_0"]["y"] += 2

    result = FormationVerifier().evaluate(
        gazebo_positions,
        formation.get_formation_offsets()
    )

    assert not result["success"]

    assert result["mean_formation_error_m"] == 1

    assert result["maximum_formation_error_m"] == 2

    assert result["formation_rmse_m"] == pytest.approx(
        math.sqrt(2)
    )

    assert not result["followers"]["x500_0"]["success"]

    assert result["followers"]["x500_2"]["success"]


def test_formation_tolerance_boundary(
    formation,
    gazebo_positions
):

    gazebo_positions["x500_0"]["y"] += 1

    result = FormationVerifier().evaluate(
        gazebo_positions,
        formation.get_formation_offsets(),
        tolerance_m=1.0
    )

    assert result["success"]


def test_vertical_formation_error(
    formation,
    gazebo_positions
):

    gazebo_positions["x500_2"]["z"] += 2

    result = FormationVerifier().evaluate(
        gazebo_positions,
        formation.get_formation_offsets()
    )

    assert not result["success"]

    assert result["maximum_formation_error_m"] == 2


def test_insufficient_separation(
    formation,
    gazebo_positions
):

    gazebo_positions["x500_0"]["x"] = 4

    result = FormationVerifier().evaluate(
        gazebo_positions,
        formation.get_formation_offsets(),
        tolerance_m=10.0,
        minimum_separation_m=2.0
    )

    assert not result["success"]

    assert result["checks"]["formation_accuracy"]

    assert not result["checks"]["minimum_separation"]

    assert result["minimum_separation_m"] == 1


def test_pairwise_separation_count(
    formation,
    gazebo_positions
):

    result = FormationVerifier().evaluate(
        gazebo_positions,
        formation.get_formation_offsets()
    )

    assert len(result["pairwise_separations"]) == 3


def test_formation_translation_invariance(
    formation,
    gazebo_positions
):

    for sample in gazebo_positions.values():

        sample["x"] += 20
        sample["y"] += 10
        sample["z"] += 5

    result = FormationVerifier().evaluate(
        gazebo_positions,
        formation.get_formation_offsets()
    )

    assert result["success"]

    assert result["maximum_formation_error_m"] == 0


def test_missing_vehicle(
    formation,
    gazebo_positions
):

    del gazebo_positions["x500_2"]

    with pytest.raises(ValueError):

        FormationVerifier().evaluate(
            gazebo_positions,
            formation.get_formation_offsets()
        )


def test_mismatched_vehicle_identity(
    formation,
    gazebo_positions
):

    gazebo_positions["unknown"] = (
        gazebo_positions.pop("x500_2")
    )

    with pytest.raises(ValueError):

        FormationVerifier().evaluate(
            gazebo_positions,
            formation.get_formation_offsets()
        )


@pytest.mark.parametrize(
    "value",
    [
        0,
        -1,
        True,
        float("nan"),
        float("inf")
    ]
)
def test_invalid_formation_tolerance(
    formation,
    gazebo_positions,
    value
):

    with pytest.raises(ValueError):

        FormationVerifier().evaluate(
            gazebo_positions,
            formation.get_formation_offsets(),
            tolerance_m=value
        )


def test_invalid_ground_truth(
    formation,
    gazebo_positions
):

    gazebo_positions["x500_0"]["z"] = float("nan")

    with pytest.raises(ValueError):

        FormationVerifier().evaluate(
            gazebo_positions,
            formation.get_formation_offsets()
        )
