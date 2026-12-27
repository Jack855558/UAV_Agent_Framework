
import math

from verification.flight_verifier import FlightVerifier


class FormationController:

    def __init__(self, baselines, leader_name="x500_1"):

        if not isinstance(baselines, dict):

            raise ValueError(
                "Baselines must be a dictionary."
            )

        if len(baselines) != 3:

            raise ValueError(
                "Exactly three UAV baselines are required."
            )

        if leader_name not in baselines:

            raise ValueError(
                "Leader baseline is missing."
            )

        self.leader_name = leader_name

        self.origins = {}

        for name, baseline in baselines.items():

            local = baseline["px4_position"]

            gazebo = baseline["gazebo_position"]

            FlightVerifier.validate_position(local)

            for axis in ("x", "y", "z"):

                FlightVerifier.validate_number(
                    gazebo[axis],
                    axis
                )

            self.origins[name] = {
                "local": local.copy(),
                "shared": {
                    "north_m": gazebo["y"],
                    "east_m": gazebo["x"],
                    "down_m": -gazebo["z"]
                }
            }

        self.offsets = {}

        leader = self.origins[leader_name]["shared"]

        for name, origin in self.origins.items():

            shared = origin["shared"]

            self.offsets[name] = {
                axis: shared[axis] - leader[axis]
                for axis in (
                    "north_m",
                    "east_m",
                    "down_m"
                )
            }


    def require_vehicle(self, vehicle_name):

        if vehicle_name not in self.origins:

            raise ValueError(
                f"Unknown vehicle: {vehicle_name}"
            )


    def local_to_shared(
        self,
        vehicle_name,
        local_position
    ):

        self.require_vehicle(vehicle_name)

        FlightVerifier.validate_position(
            local_position
        )

        origin = self.origins[vehicle_name]

        result = {
            axis: (
                origin["shared"][axis]
                + local_position[axis]
                - origin["local"][axis]
            )
            for axis in (
                "north_m",
                "east_m",
                "down_m"
            )
        }

        FlightVerifier.validate_position(result)

        return result


    def shared_to_local(
        self,
        vehicle_name,
        shared_position
    ):

        self.require_vehicle(vehicle_name)

        FlightVerifier.validate_position(
            shared_position
        )

        origin = self.origins[vehicle_name]

        result = {
            axis: (
                origin["local"][axis]
                + shared_position[axis]
                - origin["shared"][axis]
            )
            for axis in (
                "north_m",
                "east_m",
                "down_m"
            )
        }

        FlightVerifier.validate_position(result)

        return result


    def calculate_follower_target(
        self,
        follower_name,
        leader_shared_position
    ):

        self.require_vehicle(follower_name)

        if follower_name == self.leader_name:

            raise ValueError(
                "Leader cannot be its own follower."
            )

        FlightVerifier.validate_position(
            leader_shared_position
        )

        offset = self.offsets[follower_name]

        shared_target = {
            axis: (
                leader_shared_position[axis]
                + offset[axis]
            )
            for axis in (
                "north_m",
                "east_m",
                "down_m"
            )
        }

        return self.shared_to_local(
            follower_name,
            shared_target
        )


    def get_formation_offsets(self):

        return {
            name: offset.copy()
            for name, offset in self.offsets.items()
        }
