
from verification.scientific_evidence_verifier import (
    ScientificEvidenceVerifier
)


class ScientificVerificationGate:

    def __init__(self, verifier=None):

        self.verifier = (
            ScientificEvidenceVerifier()
            if verifier is None
            else verifier
        )

    def evaluate(
        self,
        results,
        defense_configuration,
        baselines,
        leader_name
    ):

        try:

            recipients = [
                name
                for name in baselines
                if name != leader_name
            ]

            verification = self.verifier.verify(
                configuration=defense_configuration,
                samples=results["partial_samples"],
                communication_history=results[
                    "communication_history"
                ],
                defense_history=results[
                    "defense_history"
                ],
                expected_recipients=recipients,
                leader_name=leader_name,
                baselines=baselines,
                formation_offsets=results[
                    "formation_offsets"
                ],
                defense_metrics=results[
                    "defense_metrics"
                ]
            )

            if (
                not isinstance(verification, dict)
                or type(verification.get("success"))
                is not bool
            ):

                raise ValueError(
                    "Invalid scientific verification response."
                )

        except Exception as error:

            verification = {
                "success": False,
                "behavior_verification": None,
                "target_verification": None,
                "metric_verification": None,
                "error": (
                    f"{type(error).__name__}: {error}"
                )
            }

        results["scientific_verification"] = (
            verification
        )

        results.setdefault("stages", {})[
            "scientific_verification"
        ] = {
            "success": verification["success"],
            "error": verification.get("error")
        }

        results["experiment_valid"] = (
            results.get("experiment_valid") is True
            and verification["success"] is True
        )

        return verification
