
import math

from itertools import combinations

from verification.flight_verifier import FlightVerifier


class FormationVerifier:

    def __init__(self, leader_name="x500_1"):

        self.leader_name = leader_name


    @staticmethod
    def gazebo_to_shared(position):

        for axis in ("x", "y", "z"):

            FlightVerifier.validate_number(
                position[axis],
                axis
            )

        return {
            "north_m": position["y"],
            "east_m": position["x"],
            "down_m": -position["z"]
        }


    def evaluate(
        self,
        gazebo_positions,
        expected_offsets,
        tolerance_m=1.0,
        minimum_separation_m=2.0
    ):

        FlightVerifier.validate_tolerance(
            tolerance_m
        )

        FlightVerifier.validate_tolerance(
            minimum_separation_m
        )

        if len(gazebo_positions) != 3:

            raise ValueError(
                "Three vehicle positions are required."
            )

        if set(gazebo_positions) != set(expected_offsets):

            raise ValueError(
                "Vehicle identities do not match."
            )

        if self.leader_name not in gazebo_positions:

            raise ValueError(
                "Leader position is missing."
            )

        positions = {
            name: self.gazebo_to_shared(position)
            for name, position in gazebo_positions.items()
        }

        leader = positions[self.leader_name]

        follower_results = {}

        for name, position in positions.items():

            if name == self.leader_name:

                continue

            expected = expected_offsets[name]

            FlightVerifier.validate_position(expected)

            actual = {
                axis: position[axis] - leader[axis]
                for axis in (
                    "north_m",
                    "east_m",
                    "down_m"
                )
            }

            error = FlightVerifier.calculate_position_error(
                expected,
                actual
            )

            follower_results[name] = {
                "success": error <= tolerance_m,
                "expected_offset": expected.copy(),
                "actual_offset": actual,
                "formation_error_m": error
            }

        errors = [
            result["formation_error_m"]
            for result in follower_results.values()
        ]

        separations = []

        for first, second in combinations(positions, 2):

            distance = (
                FlightVerifier.calculate_position_error(
                    positions[first],
                    positions[second]
                )
            )

            separations.append({
                "vehicles": [first, second],
                "distance_m": distance
            })

        minimum_distance = min(
            pair["distance_m"]
            for pair in separations
        )

        checks = {
            "formation_accuracy": (
                max(errors) <= tolerance_m
            ),
            "minimum_separation": (
                minimum_distance >= minimum_separation_m
            )
        }

        return {
            "success": all(checks.values()),
            "checks": checks,
            "followers": follower_results,
            "mean_formation_error_m": (
                sum(errors) / len(errors)
            ),
            "maximum_formation_error_m": max(errors),
            "formation_rmse_m": math.sqrt(
                sum(error ** 2 for error in errors)
                / len(errors)
            ),
            "minimum_separation_m": minimum_distance,
            "pairwise_separations": separations,
            "tolerance_m": tolerance_m,
            "required_separation_m": minimum_separation_m
        }
