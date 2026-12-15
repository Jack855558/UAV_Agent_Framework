
class SimulationVerifier:

    def verify_vehicle_count(self, simulation_state, expected_count):
        """
        Check whether the actual simulation contains
        the expected number of vehicles.
        """

        actual_count = len(simulation_state.get("vehicles", []))

        success = actual_count == expected_count

        return {
            "success": success,
            "expected": expected_count,
            "actual": actual_count,
            "message": (
                "Vehicle count verified."
                if success
                else "Vehicle count does not match."
            )
        }

    def verify_world_name(self, simulation_state, expected_name):
        """
        Check whether the simulation contains
        the expected world.
        """

        actual_name = simulation_state.get("world_name")

        success = actual_name == expected_name

        return {
            "success": success,
            "expected": expected_name,
            "actual": actual_name,
            "message": (
                "World name verified."
                if success
                else "World name does not match."
            )
        }
