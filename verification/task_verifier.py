
import math

from agent.requirements import TaskRequirementExtractor


class TaskVerifier:

    def __init__(self, extractor=None):

        self.extractor = (
            extractor
            if extractor is not None
            else TaskRequirementExtractor()
        )

    def validate_requirements(self, requirements):

        count = requirements.get("vehicle_count")

        if count is not None:

            if not 1 <= count <= 3:

                raise ValueError(
                    "Requested vehicle count is unsupported. "
                    "Supported counts are between 1 and 3."
                )

        spacing = requirements.get("spacing_m")

        if spacing is not None:

            if not 1 <= spacing <= 20:

                raise ValueError(
                    "Requested spacing is unsupported. "
                    "Supported spacing is between "
                    "1 and 20 metres."
                )

            if count == 1:

                raise ValueError(
                    "Spacing requires at least two UAVs."
                )

    def verify(self, task, plan):

        requirements = self.extractor.extract(task)

        self.validate_requirements(requirements)

        inputs = plan["actions"][0]["inputs"]

        defaults = {
            "vehicle_count": 1,
            "spacing_m": 3.0,
            "headless": True,
            "world_name": None
        }

        checks = {}

        for name, expected in requirements.items():

            actual = inputs.get(
                name,
                defaults[name]
            )

            if name == "spacing_m":

                success = math.isclose(
                    actual,
                    expected,
                    rel_tol=0.0,
                    abs_tol=0.001
                )

                success = (
                    success
                    and inputs.get("vehicle_count", 1) >= 2
                )

            else:

                success = actual == expected

            checks[name] = {
                "success": success,
                "expected": expected,
                "actual": actual
            }

        failed_checks = [
            name
            for name, result in checks.items()
            if not result["success"]
        ]

        success = not failed_checks

        return {
            "success": success,
            "requirements": requirements,
            "checks": checks,
            "failed_checks": failed_checks,
            "message": (
                "Extracted task requirements verified."
                if success
                else "Task requirements do not match plan."
            )
        }

    def validate(self, task, plan):

        result = self.verify(task, plan)

        if not result["success"]:

            errors = []

            for name in result["failed_checks"]:

                check = result["checks"][name]

                errors.append(
                    f"{name}: expected "
                    f"{check['expected']}, "
                    f"received {check['actual']}"
                )

            raise ValueError(
                "Task requirement mismatch: "
                + "; ".join(errors)
            )

        return result
