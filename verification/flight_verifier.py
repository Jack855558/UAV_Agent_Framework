
import math


class FlightVerifier:

    @staticmethod
    def validate_number(value, name):

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):

            raise ValueError(
                f"{name} must be a finite number."
            )


    @classmethod
    def validate_tolerance(cls, tolerance):

        cls.validate_number(
            tolerance,
            "Tolerance"
        )

        if tolerance <= 0:

            raise ValueError(
                "Tolerance must be positive."
            )


    @classmethod
    def validate_position(cls, position):

        if not isinstance(position, dict):

            raise ValueError(
                "Position must be a dictionary."
            )

        for axis in ("north_m", "east_m", "down_m"):

            if axis not in position:

                raise ValueError(
                    f"Missing position axis: {axis}."
                )

            cls.validate_number(
                position[axis],
                axis
            )


    @classmethod
    def calculate_position_error(
        cls,
        expected,
        actual
    ):

        cls.validate_position(expected)
        cls.validate_position(actual)

        return math.dist(
            [
                expected["north_m"],
                expected["east_m"],
                expected["down_m"]
            ],
            [
                actual["north_m"],
                actual["east_m"],
                actual["down_m"]
            ]
        )


    def verify_preflight(self, snapshot):

        health = snapshot["health"]
        state = snapshot["flight_state"]

        checks = {
            "local_position_ok": (
                health.get("local_position_ok") is True
            ),
            "global_position_ok": (
                health.get("global_position_ok") is True
            ),
            "home_position_ok": (
                health.get("home_position_ok") is True
            ),
            "armable": (
                health.get("armable") is True
            ),
            "disarmed": (
                state.get("armed") is False
            ),
            "on_ground": (
                state.get("in_air") is False
            )
        }

        success = all(checks.values())

        return {
            "success": success,
            "stage": "preflight",
            "checks": checks,
            "failed_checks": [
                name
                for name, passed in checks.items()
                if not passed
            ],
            "message": (
                "Preflight verification passed."
                if success
                else "Preflight verification failed."
            )
        }


    def verify_altitude(
        self,
        expected_altitude_m,
        actual_altitude_m,
        tolerance_m=0.5
    ):

        self.validate_number(
            expected_altitude_m,
            "Expected altitude"
        )

        self.validate_number(
            actual_altitude_m,
            "Actual altitude"
        )

        self.validate_tolerance(tolerance_m)

        error = abs(
            expected_altitude_m
            - actual_altitude_m
        )

        success = error <= tolerance_m

        return {
            "success": success,
            "expected_altitude_m": expected_altitude_m,
            "actual_altitude_m": actual_altitude_m,
            "error_m": error,
            "tolerance_m": tolerance_m,
            "message": (
                "Altitude verified."
                if success
                else "Altitude outside tolerance."
            )
        }


    def verify_position(
        self,
        expected,
        actual,
        tolerance_m=0.5
    ):

        self.validate_tolerance(tolerance_m)

        error = self.calculate_position_error(
            expected,
            actual
        )

        success = error <= tolerance_m

        return {
            "success": success,
            "expected": expected.copy(),
            "actual": actual.copy(),
            "error_m": error,
            "tolerance_m": tolerance_m,
            "message": (
                "Position verified."
                if success
                else "Position outside tolerance."
            )
        }


    def verify_hover(
        self,
        expected,
        samples,
        tolerance_m=0.5
    ):

        self.validate_position(expected)
        self.validate_tolerance(tolerance_m)

        if (
            not isinstance(samples, (list, tuple))
            or len(samples) < 2
        ):

            raise ValueError(
                "At least two hover samples are required."
            )

        errors = [
            self.calculate_position_error(
                expected,
                sample
            )
            for sample in samples
        ]

        mean_error = sum(errors) / len(errors)

        maximum_error = max(errors)

        rmse = math.sqrt(
            sum(error ** 2 for error in errors)
            / len(errors)
        )

        success = maximum_error <= tolerance_m

        return {
            "success": success,
            "sample_count": len(samples),
            "mean_error_m": mean_error,
            "maximum_error_m": maximum_error,
            "rmse_m": rmse,
            "tolerance_m": tolerance_m,
            "errors_m": errors,
            "message": (
                "Hover stability verified."
                if success
                else "Hover stability verification failed."
            )
        }


    def verify_landing(self, flight_state):

        checks = {
            "on_ground": (
                flight_state.get("in_air") is False
            ),
            "disarmed": (
                flight_state.get("armed") is False
            )
        }

        success = all(checks.values())

        return {
            "success": success,
            "stage": "landing",
            "checks": checks,
            "failed_checks": [
                name
                for name, passed in checks.items()
                if not passed
            ],
            "message": (
                "Landing verified."
                if success
                else "Landing verification failed."
            )
        }
