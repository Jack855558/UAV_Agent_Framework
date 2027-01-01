
from collections import Counter
from math import isfinite

from verification.defense_behavior_verifier import (
    DefenseBehaviorVerifier
)


class ScientificEvidenceVerifier:

    POSITION_KEYS = (
        "north_m",
        "east_m",
        "down_m"
    )

    def __init__(self, tolerance=1e-6):

        self.behavior_verifier = (
            DefenseBehaviorVerifier(
                tolerance=tolerance
            )
        )

    def equivalent(self, expected, actual):

        return self.behavior_verifier.equivalent(
            expected,
            actual
        )

    @staticmethod
    def validate_number(value):

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(value)
        ):

            raise ValueError(
                "Expected a finite numeric value."
            )

        return value

    def validate_position(self, position):

        if (
            not isinstance(position, dict)
            or set(position) != set(self.POSITION_KEYS)
        ):

            raise ValueError(
                "Invalid position structure."
            )

        for value in position.values():

            self.validate_number(value)

        return position.copy()

    def shared_origin(self, baseline):

        gazebo = baseline["gazebo_position"]

        return {
            "north_m": self.validate_number(
                gazebo["y"]
            ),
            "east_m": self.validate_number(
                gazebo["x"]
            ),
            "down_m": -self.validate_number(
                gazebo["z"]
            )
        }

    def reconstruct_offsets(
        self,
        baselines,
        leader_name
    ):

        leader = self.shared_origin(
            baselines[leader_name]
        )

        offsets = {}

        for name, baseline in baselines.items():

            origin = self.shared_origin(
                baseline
            )

            offsets[name] = {
                axis: origin[axis] - leader[axis]
                for axis in self.POSITION_KEYS
            }

        return offsets

    def reconstruct_target(
        self,
        leader_position,
        follower_name,
        baselines,
        offsets
    ):

        position = self.validate_position(
            leader_position
        )

        baseline = baselines[follower_name]

        local = self.validate_position(
            baseline["px4_position"]
        )

        shared = self.shared_origin(
            baseline
        )

        target = {
            axis: (
                position[axis]
                + offsets[follower_name][axis]
                - shared[axis]
                + local[axis]
            )
            for axis in self.POSITION_KEYS
        }

        return self.validate_position(target)

    def verify_targets(
        self,
        samples,
        baselines,
        formation_offsets,
        leader_name,
        expected_recipients
    ):

        mismatches = []

        expected_vehicles = {
            leader_name,
            *expected_recipients
        }

        if set(baselines) != expected_vehicles:

            raise ValueError(
                "Baseline vehicle identities do not match."
            )

        offsets = self.reconstruct_offsets(
            baselines,
            leader_name
        )

        offsets_correct = self.equivalent(
            offsets,
            formation_offsets
        )

        if not offsets_correct:

            mismatches.append({
                "check": "formation_offsets",
                "expected": offsets,
                "actual": formation_offsets
            })

        targets_checked = 0
        holds_checked = 0

        for sample in samples:

            sequence = sample["message"]["sequence"]

            for recipient in expected_recipients:

                update = sample[
                    "follower_updates"
                ][recipient]

                decision = update[
                    "defense_decision"
                ]

                status = decision["status"]

                if status == "hold":

                    holds_checked += 1

                    if (
                        update["target"] is not None
                        or update["command_attempted"]
                        is not False
                        or update.get("command")
                        is not None
                    ):

                        mismatches.append({
                            "check": "hold_target",
                            "sequence": sequence,
                            "recipient": recipient
                        })

                    continue

                if status not in {
                    "received",
                    "predicted"
                }:

                    raise ValueError(
                        "Unsupported decision status."
                    )

                expected = self.reconstruct_target(
                    decision["position"],
                    recipient,
                    baselines,
                    offsets
                )

                targets_checked += 1

                actual = update["target"]

                command_target = update[
                    "command"
                ]["target"]

                expected_command = {
                    **expected,
                    "yaw_deg": 0.0
                }

                if not self.equivalent(
                    expected,
                    actual
                ):

                    mismatches.append({
                        "check": "follower_target",
                        "sequence": sequence,
                        "recipient": recipient,
                        "expected": expected,
                        "actual": actual
                    })

                if not self.equivalent(
                    expected_command,
                    command_target
                ):

                    mismatches.append({
                        "check": "command_target",
                        "sequence": sequence,
                        "recipient": recipient,
                        "expected": expected_command,
                        "actual": command_target
                    })

        return {
            "success": not mismatches,
            "formation_offsets_correct": (
                offsets_correct
            ),
            "targets_checked": targets_checked,
            "holds_checked": holds_checked,
            "mismatches": mismatches
        }

    @staticmethod
    def summarize_records(records):

        statuses = Counter(
            record["decision"]["status"]
            for record in records
        )

        if set(statuses) - {
            "received",
            "predicted",
            "hold"
        }:

            raise ValueError(
                "Unknown defense decision status."
            )

        missing = [
            record
            for record in records
            if record["message_received"] is False
        ]

        predictions_during_loss = sum(
            record["decision"]["status"]
            == "predicted"
            for record in missing
        )

        return {
            "total_decisions": len(records),
            "received_decisions": statuses["received"],
            "prediction_decisions": statuses["predicted"],
            "hold_decisions": statuses["hold"],
            "missing_messages": len(missing),
            "predictions_during_loss": (
                predictions_during_loss
            )
        }

    def reconstruct_metrics(self, history):

        metrics = self.summarize_records(
            history
        )

        missing = [
            record
            for record in history
            if record["message_received"] is False
        ]

        metrics["holds_during_loss"] = sum(
            record["decision"]["status"] == "hold"
            for record in missing
        )

        metrics["prediction_coverage"] = (
            metrics["predictions_during_loss"]
            / len(missing)
            if missing
            else None
        )

        metrics["fallback_reasons"] = dict(
            Counter(
                record["decision"]["reason"]
                for record in history
                if record["decision"]["status"]
                == "hold"
            )
        )

        recipients = {
            record["recipient"]
            for record in history
        }

        metrics["recipients"] = {
            recipient: self.summarize_records([
                record
                for record in history
                if record["recipient"] == recipient
            ])
            for recipient in sorted(recipients)
        }

        return metrics

    def verify_metrics(
        self,
        defense_history,
        recorded_metrics
    ):

        expected = self.reconstruct_metrics(
            defense_history
        )

        mismatches = []

        for key in sorted(
            set(expected) | set(recorded_metrics)
        ):

            if (
                key not in expected
                or key not in recorded_metrics
                or not self.equivalent(
                    expected[key],
                    recorded_metrics[key]
                )
            ):

                mismatches.append({
                    "metric": key,
                    "expected": expected.get(key),
                    "actual": recorded_metrics.get(key)
                })

        return {
            "success": not mismatches,
            "expected_metrics": expected,
            "mismatches": mismatches
        }

    def verify(
        self,
        configuration,
        samples,
        communication_history,
        defense_history,
        expected_recipients,
        leader_name,
        baselines,
        formation_offsets,
        defense_metrics
    ):

        result = {
            "success": False,
            "behavior_verification": None,
            "target_verification": None,
            "metric_verification": None,
            "error": None
        }

        try:

            expected_recipients = list(
                expected_recipients
            )

            if (
                not expected_recipients
                or len(set(expected_recipients))
                != len(expected_recipients)
                or leader_name in expected_recipients
            ):

                raise ValueError(
                    "Invalid expected recipients."
                )

            behavior = self.behavior_verifier.verify(
                configuration=configuration,
                samples=samples,
                communication_history=(
                    communication_history
                ),
                defense_history=defense_history,
                expected_recipients=(
                    expected_recipients
                ),
                leader_name=leader_name
            )

            result["behavior_verification"] = (
                behavior
            )

            if not behavior["success"]:

                result["error"] = (
                    "Defense behavior verification failed."
                )

                return result

            targets = self.verify_targets(
                samples=samples,
                baselines=baselines,
                formation_offsets=formation_offsets,
                leader_name=leader_name,
                expected_recipients=(
                    expected_recipients
                )
            )

            result["target_verification"] = (
                targets
            )

            metrics = self.verify_metrics(
                defense_history,
                defense_metrics
            )

            result["metric_verification"] = (
                metrics
            )

            result["success"] = (
                targets["success"]
                and metrics["success"]
            )

            if not result["success"]:

                result["error"] = (
                    "Scientific evidence mismatch."
                )

        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            IndexError,
            ArithmeticError
        ) as error:

            result["error"] = (
                f"Invalid scientific evidence: "
                f"{type(error).__name__}: {error}"
            )

        return result
