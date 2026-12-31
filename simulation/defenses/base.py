
from abc import ABC, abstractmethod
from math import isfinite

from verification.flight_verifier import FlightVerifier


class CommunicationDefense(ABC):

    name = None

    @abstractmethod
    def resolve(self, recipient, message, now):
        pass

    @abstractmethod
    def reset(self):
        pass

    @abstractmethod
    def get_configuration(self):
        pass

    @staticmethod
    def validate_time(value, name):

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(value)
            or value < 0
        ):

            raise ValueError(
                f"{name} must be a finite, non-negative number."
            )

    @classmethod
    def validate_input(cls, recipient, message, now):

        if not isinstance(recipient, str) or not recipient:

            raise ValueError(
                "A valid recipient is required."
            )

        cls.validate_time(now, "Current time")

        if message is None:
            return

        if not isinstance(message, dict):

            raise ValueError(
                "Message must be a dictionary."
            )

        if not isinstance(message.get("sender"), str) or not message["sender"]:

            raise ValueError(
                "A valid sender is required."
            )

        if (
            type(message.get("sequence")) is not int
            or message["sequence"] <= 0
        ):

            raise ValueError(
                "A positive message sequence is required."
            )

        if message.get("recipient", recipient) != recipient:

            raise ValueError(
                "Message recipient does not match."
            )

        cls.validate_time(
            message.get("timestamp"),
            "Message timestamp"
        )

        if message["timestamp"] > now:

            raise ValueError(
                "Message timestamp cannot be in the future."
            )

        FlightVerifier.validate_position(
            message.get("position")
        )

    def build_decision(
        self,
        recipient,
        status,
        position=None,
        reason=None,
        message_age_seconds=None,
        source_sequences=None
    ):

        return {
            "defense": self.name,
            "recipient": recipient,
            "status": status,
            "position": (
                position.copy()
                if position is not None
                else None
            ),
            "reason": reason,
            "message_age_seconds": message_age_seconds,
            "source_sequences": list(
                source_sequences or []
            )
        }
