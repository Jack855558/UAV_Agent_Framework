
class DefenseVerifier:

    @staticmethod
    def verify_configuration(
        expected_configuration,
        actual_configuration
    ):

        expected = expected_configuration.copy()

        actual = actual_configuration.copy()

        mismatches = []

        for key in sorted(
            set(expected) | set(actual)
        ):

            if (
                key not in expected
                or key not in actual
                or expected[key] != actual[key]
            ):

                mismatches.append({
                    "parameter": key,
                    "expected": expected.get(key),
                    "actual": actual.get(key)
                })

        return {
            "success": len(mismatches) == 0,
            "expected_configuration": expected,
            "actual_configuration": actual,
            "mismatches": mismatches,
            "message": (
                "Defense configuration verified."
                if not mismatches
                else "Defense configuration mismatch."
            )
        }
