
import time

from verification.flight_verifier import FlightVerifier


class CommunicationChannel:

    def __init__(self):

        self.sequence = 0

        self.history = []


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

        delivered = {
            **message,
            "recipient": recipient,
            "position": message["position"].copy()
        }

        self.history.append({
            "sender": message["sender"],
            "recipient": recipient,
            "sequence": message["sequence"],
            "delivered": True,
            "timestamp": time.monotonic()
        })

        return delivered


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


    def reset(self):

        self.sequence = 0

        self.history.clear()
