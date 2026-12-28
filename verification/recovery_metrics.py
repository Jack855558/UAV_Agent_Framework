
class RecoveryMetrics:

    @staticmethod
    def calculate(
        samples,
        disturbance_end_seconds=0.0
    ):

        if disturbance_end_seconds < 0:

            raise ValueError(
                "Disturbance end cannot be negative."
            )

        eligible = [
            sample
            for sample in samples
            if sample["elapsed_seconds"]
            >= disturbance_end_seconds
        ]

        recovery_time = None

        recovery_timestamp = None

        for index, sample in enumerate(eligible):

            remaining = eligible[index:]

            if len(remaining) < 2:

                continue

            stable = all(
                observation["formation"]["checks"][
                    "formation_accuracy"
                ]
                for observation in remaining
            )

            if stable:

                recovery_timestamp = (
                    sample["elapsed_seconds"]
                )

                recovery_time = (
                    recovery_timestamp
                    - disturbance_end_seconds
                )

                break

        inaccurate_samples = sum(
            not sample["formation"]["checks"][
                "formation_accuracy"
            ]
            for sample in samples
        )

        return {
            "recovered": (
                recovery_time is not None
            ),
            "recovery_time_seconds": recovery_time,
            "recovery_timestamp_seconds": (
                recovery_timestamp
            ),
            "reference_time_seconds": (
                disturbance_end_seconds
            ),
            "inaccurate_samples": inaccurate_samples,
            "eligible_samples": len(eligible),
            "definition": (
                "First eligible accurate sample "
                "followed by at least one additional "
                "sample, with all remaining samples "
                "within formation tolerance."
            )
        }
