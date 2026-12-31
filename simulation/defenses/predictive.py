
from collections import deque
from math import hypot, isfinite

from simulation.defenses.base import CommunicationDefense


class PredictiveDefense(CommunicationDefense):

    name = "predictive"

    POSITION_KEYS = (
        "north_m",
        "east_m",
        "down_m"
    )

    def __init__(
        self,
        max_prediction_seconds=3.0,
        max_speed_m_s=3.0,
        max_observation_gap_seconds=3.0
    ):

        parameters = {
            "max_prediction_seconds": max_prediction_seconds,
            "max_speed_m_s": max_speed_m_s,
            "max_observation_gap_seconds": (
                max_observation_gap_seconds
            )
        }

        for name, value in parameters.items():

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
                or value <= 0
            ):

                raise ValueError(
                    f"{name} must be finite and positive."
                )

        self.max_prediction_seconds = (
            max_prediction_seconds
        )

        self.max_speed_m_s = max_speed_m_s

        self.max_observation_gap_seconds = (
            max_observation_gap_seconds
        )

        self.histories = {}

    def reset(self):

        self.histories.clear()

    def get_configuration(self):

        return {
            "name": self.name,
            "max_prediction_seconds": (
                self.max_prediction_seconds
            ),
            "max_speed_m_s": (
                self.max_speed_m_s
            ),
            "max_observation_gap_seconds": (
                self.max_observation_gap_seconds
            )
        }

    def get_history(self, recipient):

        return self.histories.setdefault(
            recipient,
            deque(maxlen=2)
        )

    def remember_message(self, recipient, message):

        history = self.get_history(recipient)

        if history:

            previous = history[-1]

            if message["sender"] != previous["sender"]:

                return False

            if (
                message["sequence"] <= previous["sequence"]
                or message["timestamp"] <= previous["timestamp"]
            ):

                return False

        history.append({
            "sender": message["sender"],
            "sequence": message["sequence"],
            "timestamp": message["timestamp"],
            "position": message["position"].copy()
        })

        return True

    def calculate_velocity(self, first, second):

        elapsed = (
            second["timestamp"]
            - first["timestamp"]
        )

        if (
            elapsed <= 0
            or elapsed > self.max_observation_gap_seconds
        ):

            return None

        velocity = {
            key: (
                second["position"][key]
                - first["position"][key]
            ) / elapsed
            for key in self.POSITION_KEYS
        }

        speed = hypot(*velocity.values())

        if not isfinite(speed):

            return None

        if speed > self.max_speed_m_s:

            scale = self.max_speed_m_s / speed

            velocity = {
                key: value * scale
                for key, value in velocity.items()
            }

        return velocity

    def predict(self, recipient, now):

        history = self.get_history(recipient)

        sequences = [
            message["sequence"]
            for message in history
        ]

        if len(history) < 2:

            return self.build_decision(
                recipient=recipient,
                status="hold",
                reason="insufficient_history",
                source_sequences=sequences
            )

        first, second = history

        age = now - second["timestamp"]

        if age < 0:

            raise ValueError(
                "Prediction time precedes stored observation."
            )

        if age > self.max_prediction_seconds:

            return self.build_decision(
                recipient=recipient,
                status="hold",
                reason="prediction_horizon_exceeded",
                message_age_seconds=age,
                source_sequences=sequences
            )

        velocity = self.calculate_velocity(
            first,
            second
        )

        if velocity is None:

            return self.build_decision(
                recipient=recipient,
                status="hold",
                reason="invalid_observation_interval",
                message_age_seconds=age,
                source_sequences=sequences
            )

        predicted_position = {
            key: (
                second["position"][key]
                + velocity[key] * age
            )
            for key in self.POSITION_KEYS
        }

        if not all(
            isfinite(value)
            for value in predicted_position.values()
        ):

            return self.build_decision(
                recipient=recipient,
                status="hold",
                reason="invalid_prediction",
                message_age_seconds=age,
                source_sequences=sequences
            )

        return self.build_decision(
            recipient=recipient,
            status="predicted",
            position=predicted_position,
            reason="constant_velocity_prediction",
            message_age_seconds=age,
            source_sequences=sequences
        )

    def resolve(self, recipient, message, now):

        self.validate_input(
            recipient,
            message,
            now
        )

        if message is not None:

            age = now - message["timestamp"]

            if age > self.max_prediction_seconds:

                return self.build_decision(
                    recipient=recipient,
                    status="hold",
                    reason="stale_message",
                    message_age_seconds=age
                )

            accepted = self.remember_message(
                recipient,
                message
            )

            if not accepted:

                return self.build_decision(
                    recipient=recipient,
                    status="hold",
                    reason="out_of_order_or_unexpected_message"
                )

            return self.build_decision(
                recipient=recipient,
                status="received",
                position=message["position"],
                reason="fresh_message",
                message_age_seconds=age,
                source_sequences=[
                    message["sequence"]
                ]
            )

        return self.predict(
            recipient,
            now
        )
