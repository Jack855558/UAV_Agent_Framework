
import random

from verification.flight_verifier import FlightVerifier


class CommunicationDisturbance:

    SUPPORTED_MODES = {
        "healthy",
        "random_loss",
        "interruption"
    }


    def __init__(
        self,
        mode="healthy",
        loss_probability=0.0,
        start_seconds=0.0,
        end_seconds=5.0,
        seed=42
    ):

        if mode not in self.SUPPORTED_MODES:

            raise ValueError(
                "Unsupported disturbance mode."
            )

        for name, value in (
            ("loss_probability", loss_probability),
            ("start_seconds", start_seconds),
            ("end_seconds", end_seconds)
        ):

            FlightVerifier.validate_number(
                value,
                name
            )

        if not 0.0 <= loss_probability <= 1.0:

            raise ValueError(
                "Loss probability must be between 0 and 1."
            )

        if start_seconds < 0:

            raise ValueError(
                "Start time cannot be negative."
            )

        if end_seconds <= start_seconds:

            raise ValueError(
                "End time must exceed start time."
            )

        if type(seed) is not int:

            raise ValueError(
                "Seed must be an integer."
            )

        self.mode = mode

        self.loss_probability = loss_probability

        self.start_seconds = start_seconds

        self.end_seconds = end_seconds

        self.seed = seed

        self.random = random.Random(seed)


    def evaluate(self, elapsed_seconds):

        FlightVerifier.validate_number(
            elapsed_seconds,
            "elapsed_seconds"
        )

        if elapsed_seconds < 0:

            raise ValueError(
                "Elapsed time cannot be negative."
            )

        dropped = False

        reason = None

        if self.mode == "random_loss":

            dropped = (
                self.random.random()
                < self.loss_probability
            )

            if dropped:

                reason = "random_loss"

        elif self.mode == "interruption":

            dropped = (
                self.start_seconds
                <= elapsed_seconds
                < self.end_seconds
            )

            if dropped:

                reason = "communication_interruption"

        return {
            "delivered": not dropped,
            "reason": reason,
            "mode": self.mode,
            "elapsed_seconds": elapsed_seconds
        }


    def get_configuration(self):

        return {
            "mode": self.mode,
            "loss_probability": self.loss_probability,
            "start_seconds": self.start_seconds,
            "end_seconds": self.end_seconds,
            "seed": self.seed
        }


    def reset(self):

        self.random.seed(self.seed)
