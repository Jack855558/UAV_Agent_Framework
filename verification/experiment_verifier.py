
import random

from simulation.communication.disturbance import (
    CommunicationDisturbance
)


class ExperimentVerifier:

    @staticmethod
    def verify_communication(
        configuration,
        history,
        expected_recipients,
        published_messages
    ):

        disturbance = CommunicationDisturbance(
            **configuration
        )

        expected_recipients = set(
            expected_recipients
        )

        expected_pairs = {
            (sequence, recipient)
            for sequence in range(
                1,
                published_messages + 1
            )
            for recipient in expected_recipients
        }

        observed_pairs = [
            (
                record["sequence"],
                record["recipient"]
            )
            for record in history
        ]

        identity_check = (
            set(observed_pairs) == expected_pairs
            and len(observed_pairs)
            == len(expected_pairs)
        )

        decisions_correct = True

        mismatches = []

        random_generator = random.Random(
            disturbance.seed
        )

        for record in history:

            elapsed = record["elapsed_seconds"]

            expected_delivery = True

            if disturbance.mode == "random_loss":

                expected_delivery = (
                    random_generator.random()
                    >= disturbance.loss_probability
                )

            elif disturbance.mode == "interruption":

                expected_delivery = not (
                    disturbance.start_seconds
                    <= elapsed
                    < disturbance.end_seconds
                )

            if (
                record["delivered"]
                is not expected_delivery
            ):

                decisions_correct = False

                mismatches.append({
                    "sequence": record["sequence"],
                    "recipient": record["recipient"],
                    "expected_delivery": (
                        expected_delivery
                    ),
                    "actual_delivery": (
                        record["delivered"]
                    )
                })

        attempted = len(history)

        delivered = sum(
            record["delivered"] is True
            for record in history
        )

        dropped = attempted - delivered

        checks = {
            "messages_published": (
                published_messages > 0
            ),
            "delivery_records_complete": (
                identity_check
            ),
            "delivery_decisions_correct": (
                decisions_correct
            ),
            "disturbance_mode_correct": all(
                record["disturbance_mode"]
                == disturbance.mode
                for record in history
            )
        }

        if disturbance.mode == "interruption":

            checks["interruption_observed"] = any(
                disturbance.start_seconds
                <= record["elapsed_seconds"]
                < disturbance.end_seconds
                for record in history
            )

            checks["post_interruption_observed"] = any(
                record["elapsed_seconds"]
                >= disturbance.end_seconds
                for record in history
            )

        return {
            "success": all(checks.values()),
            "checks": checks,
            "configuration": configuration.copy(),
            "attempted_deliveries": attempted,
            "successful_deliveries": delivered,
            "failed_deliveries": dropped,
            "delivery_rate": (
                delivered / attempted
                if attempted else None
            ),
            "disturbance_observed": dropped > 0,
            "mismatches": mismatches
        }


    @staticmethod
    def verify_execution(
        control,
        communication_verification,
        command_failures
    ):

        checks = {
            "control_completed": (
                control.get("completed") is True
            ),
            "sufficient_measurements": (
                control.get("sample_count", 0) >= 2
            ),
            "communication_verified": (
                communication_verification.get(
                    "success"
                ) is True
            ),
            "no_unexpected_command_failures": (
                command_failures == 0
            )
        }

        return {
            "success": all(checks.values()),
            "checks": checks,
            "stop_reason": control.get(
                "stop_reason"
            ),
            "command_failures": command_failures
        }
