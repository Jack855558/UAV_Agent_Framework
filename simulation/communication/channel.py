
import time

from verification.flight_verifier import FlightVerifier

from simulation.communication.disturbance import (
    CommunicationDisturbance
)


class CommunicationChannel:

    def __init__(self, disturbance=None):

        self.sequence = 0

        self.history = []

        self.disturbance = (
            disturbance
            if disturbance is not None
            else CommunicationDisturbance()
        )

        self.started_at = time.monotonic()


    def publish_position(
        self,
        sender,
        position
    ):

        if not isinstance(sender, str) or not sender:

            raise ValueError(
                "A valid sender is required."
            )

        FlightVerifier.validate_position(position)

        self.sequence += 1

        return {
            "sender": sender,
            "sequence": self.sequence,
            "timestamp": time.monotonic(),
            "position": position.copy()
        }


    def deliver(self, message, recipient):

        if not isinstance(recipient, str) or not recipient:

            raise ValueError(
                "A valid recipient is required."
            )

        FlightVerifier.validate_position(
            message["position"]
        )

        elapsed = (
            time.monotonic() - self.started_at
        )

        decision = self.disturbance.evaluate(
            elapsed
        )

        self.history.append({
            "sender": message["sender"],
            "recipient": recipient,
            "sequence": message["sequence"],
            "delivered": decision["delivered"],
            "reason": decision["reason"],
            "disturbance_mode": decision["mode"],
            "elapsed_seconds": elapsed,
            "timestamp": time.monotonic()
        })

        if not decision["delivered"]:

            return None

        return {
            **message,
            "recipient": recipient,
            "position": message["position"].copy()
        }


    def get_statistics(self):

        attempted = len(self.history)

        delivered = sum(
            record["delivered"] is True
            for record in self.history
        )

        return {
            "published_messages": self.sequence,
            "attempted_deliveries": attempted,
            "successful_deliveries": delivered,
            "failed_deliveries": attempted - delivered,
            "delivery_rate": (
                delivered / attempted
                if attempted else None
            )
        }


    def get_recipient_statistics(self):

        recipients = {}

        for record in self.history:

            name = record["recipient"]

            statistics = recipients.setdefault(
                name,
                {
                    "attempted_deliveries": 0,
                    "successful_deliveries": 0,
                    "failed_deliveries": 0
                }
            )

            statistics["attempted_deliveries"] += 1

            if record["delivered"]:

                statistics["successful_deliveries"] += 1

            else:

                statistics["failed_deliveries"] += 1

        for statistics in recipients.values():

            statistics["delivery_rate"] = (
                statistics["successful_deliveries"]
                / statistics["attempted_deliveries"]
            )

        return recipients


    def get_configuration(self):

        return self.disturbance.get_configuration()


    def reset(self):

        self.sequence = 0

        self.history.clear()

        self.disturbance.reset()

        self.started_at = time.monotonic()
