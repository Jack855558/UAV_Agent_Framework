
import math


class SwarmMetrics:

    @staticmethod
    def summarize(samples):

        if not samples:

            raise ValueError(
                "At least one sample is required."
            )

        errors = []

        separations = []

        follower_errors = {}

        valid_formation_samples = 0

        separation_violations = 0

        collection_times = []

        for sample in samples:

            formation = sample["formation"]

            if formation["checks"][
                "formation_accuracy"
            ]:

                valid_formation_samples += 1

            if not formation["checks"][
                "minimum_separation"
            ]:

                separation_violations += 1

            separations.append(
                formation["minimum_separation_m"]
            )

            collection_times.append(
                sample["collection_seconds"]
            )

            for name, result in formation[
                "followers"
            ].items():

                error = result["formation_error_m"]

                errors.append(error)

                follower_errors.setdefault(
                    name,
                    []
                ).append(error)

        followers = {}

        for name, values in follower_errors.items():

            followers[name] = {
                "sample_count": len(values),
                "mean_error_m": (
                    sum(values) / len(values)
                ),
                "maximum_error_m": max(values),
                "rmse_m": math.sqrt(
                    sum(value ** 2 for value in values)
                    / len(values)
                )
            }

        return {
            "sample_count": len(samples),
            "mean_formation_error_m": (
                sum(errors) / len(errors)
            ),
            "maximum_formation_error_m": max(errors),
            "formation_rmse_m": math.sqrt(
                sum(error ** 2 for error in errors)
                / len(errors)
            ),
            "minimum_separation_m": min(separations),
            "formation_accuracy_rate": (
                valid_formation_samples / len(samples)
            ),
            "separation_violations": separation_violations,
            "mean_collection_seconds": (
                sum(collection_times)
                / len(collection_times)
            ),
            "maximum_collection_seconds": (
                max(collection_times)
            ),
            "followers": followers
        }
