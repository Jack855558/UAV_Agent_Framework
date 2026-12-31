
from simulation.defenses.base import CommunicationDefense


class NoDefense(CommunicationDefense):

    name = "none"

    def resolve(self, recipient, message, now):

        self.validate_input(
            recipient,
            message,
            now
        )

        if message is None:

            return self.build_decision(
                recipient=recipient,
                status="hold",
                reason="message_unavailable"
            )

        return self.build_decision(
            recipient=recipient,
            status="received",
            position=message["position"],
            reason="fresh_message",
            message_age_seconds=(
                now - message["timestamp"]
            ),
            source_sequences=[
                message["sequence"]
            ]
        )

    def reset(self):

        pass

    def get_configuration(self):

        return {
            "name": self.name
        }
