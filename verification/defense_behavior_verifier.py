
from math import hypot, isfinite, isclose


class DefenseBehaviorVerifier:

    POSITION_KEYS = (
        "north_m",
        "east_m",
        "down_m"
    )

    def __init__(self, tolerance=1e-6):

        self.tolerance = tolerance

    def equivalent(self, expected, actual):

        if isinstance(expected, bool):
            return type(actual) is bool and expected == actual

        if isinstance(expected, (int, float)):

            return (
                not isinstance(actual, bool)
                and isinstance(actual, (int, float))
                and isfinite(expected)
                and isfinite(actual)
                and isclose(
                    expected,
                    actual,
                    rel_tol=0,
                    abs_tol=self.tolerance
                )
            )

        if isinstance(expected, dict):

            return (
                isinstance(actual, dict)
                and expected.keys() == actual.keys()
                and all(
                    self.equivalent(expected[key], actual[key])
                    for key in expected
                )
            )

        if isinstance(expected, list):

            return (
                isinstance(actual, list)
                and len(expected) == len(actual)
                and all(
                    self.equivalent(a, b)
                    for a, b in zip(expected, actual)
                )
            )

        return expected == actual

    @staticmethod
    def decision(
        defense,
        recipient,
        status,
        reason,
        position=None,
        age=None,
        sequences=None
    ):

        return {
            "defense": defense,
            "recipient": recipient,
            "status": status,
            "position": position,
            "reason": reason,
            "message_age_seconds": age,
            "source_sequences": (
                [] if sequences is None else sequences
            )
        }

    def reconstruct(
        self,
        configuration,
        recipient,
        message,
        now,
        history
    ):

        name = configuration["name"]

        def build(status, reason, **kwargs):

            return self.decision(
                name,
                recipient,
                status,
                reason,
                **kwargs
            )

        if name == "none":

            if message is None:

                return build(
                    "hold",
                    "message_unavailable"
                )

            return build(
                "received",
                "fresh_message",
                position=message["position"],
                age=now - message["timestamp"],
                sequences=[message["sequence"]]
            )

        if name != "predictive":

            raise ValueError(
                f"Unsupported defense: {name}"
            )

        horizon = configuration[
            "max_prediction_seconds"
        ]

        speed_limit = configuration[
            "max_speed_m_s"
        ]

        gap_limit = configuration[
            "max_observation_gap_seconds"
        ]

        if message is not None:

            age = now - message["timestamp"]

            if age > horizon:

                return build(
                    "hold",
                    "stale_message",
                    age=age
                )

            if history:

                previous = history[-1]

                if (
                    message["sender"] != previous["sender"]
                    or message["sequence"] <= previous["sequence"]
                    or message["timestamp"] <= previous["timestamp"]
                ):

                    return build(
                        "hold",
                        "out_of_order_or_unexpected_message"
                    )

            history.append(message)
            history[:] = history[-2:]

            return build(
                "received",
                "fresh_message",
                position=message["position"],
                age=age,
                sequences=[message["sequence"]]
            )

        sequences = [
            entry["sequence"]
            for entry in history
        ]

        if len(history) < 2:

            return build(
                "hold",
                "insufficient_history",
                sequences=sequences
            )

        first, second = history

        age = now - second["timestamp"]

        if age < 0:

            raise ValueError(
                "Prediction precedes its source observation."
            )

        if age > horizon:

            return build(
                "hold",
                "prediction_horizon_exceeded",
                age=age,
                sequences=sequences
            )

        interval = (
            second["timestamp"]
            - first["timestamp"]
        )

        if interval <= 0 or interval > gap_limit:

            return build(
                "hold",
                "invalid_observation_interval",
                age=age,
                sequences=sequences
            )

        displacement = [
            second["position"][key]
            - first["position"][key]
            for key in self.POSITION_KEYS
        ]

        speed = hypot(*[
            value / interval
            for value in displacement
        ])

        if not isfinite(speed):

            return build(
                "hold",
                "invalid_observation_interval",
                age=age,
                sequences=sequences
            )

        scale = (
            min(1.0, speed_limit / speed)
            if speed > 0
            else 1.0
        )

        predicted = {
            key: (
                second["position"][key]
                + displacement[index]
                / interval * scale * age
            )
            for index, key in enumerate(
                self.POSITION_KEYS
            )
        }

        if not all(
            isfinite(value)
            for value in predicted.values()
        ):

            return build(
                "hold",
                "invalid_prediction",
                age=age,
                sequences=sequences
            )

        return build(
            "predicted",
            "constant_velocity_prediction",
            position=predicted,
            age=age,
            sequences=sequences
        )

    def verify(
        self,
        configuration,
        samples,
        communication_history,
        defense_history,
        expected_recipients,
        leader_name
    ):

        mismatches = []

        checks = {
            "supported_configuration": True,
            "published_messages_valid": True,
            "communication_evidence_complete": True,
            "defense_evidence_complete": True,
            "message_availability_correct": True,
            "decision_timing_correct": True,
            "defense_decisions_correct": True,
            "command_evidence_consistent": True
        }

        def fail(
            check,
            message,
            sequence=None,
            recipient=None,
            expected=None,
            actual=None
        ):

            checks[check] = False

            mismatches.append({
                "check": check,
                "message": message,
                "sequence": sequence,
                "recipient": recipient,
                "expected": expected,
                "actual": actual
            })

        def result():

            success = all(checks.values())

            return {
                "success": success,
                "checks": checks,
                "mismatches": mismatches,
                "sample_count": len(samples),
                "communication_record_count": len(
                    communication_history
                ),
                "defense_decision_count": len(
                    defense_history
                ),
                "message": (
                    "Defense behavior verified."
                    if success
                    else "Defense behavior verification failed."
                )
            }

        name = configuration.get("name")

        if name not in {"none", "predictive"}:

            fail(
                "supported_configuration",
                "Unsupported defense configuration."
            )

            return result()

        if name == "predictive":

            for parameter in (
                "max_prediction_seconds",
                "max_speed_m_s",
                "max_observation_gap_seconds"
            ):

                value = configuration.get(parameter)

                if (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or not isfinite(value)
                    or value <= 0
                ):

                    fail(
                        "supported_configuration",
                        f"Invalid parameter: {parameter}"
                    )

            if not checks["supported_configuration"]:
                return result()

        recipients = set(expected_recipients)

        if not samples or not recipients:

            fail(
                "published_messages_valid",
                "Missing samples or expected recipients."
            )

            return result()

        messages = {}
        sample_index = {}
        previous_timestamp = -1

        for index, sample in enumerate(samples, start=1):

            message = sample.get("message", {})
            sequence = message.get("sequence")
            timestamp = message.get("timestamp")
            position = message.get("position")

            valid_position = (
                isinstance(position, dict)
                and set(position) == set(self.POSITION_KEYS)
                and all(
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and isfinite(value)
                    for value in position.values()
                )
            )

            if (
                type(sequence) is not int
                or sequence != index
                or message.get("sender") != leader_name
                or not isinstance(timestamp, (int, float))
                or isinstance(timestamp, bool)
                or not isfinite(timestamp)
                or timestamp < 0
                or timestamp <= previous_timestamp
                or not valid_position
                or not self.equivalent(
                    position,
                    sample.get("leader_position")
                )
            ):

                fail(
                    "published_messages_valid",
                    "Invalid published message.",
                    sequence=sequence
                )

                continue

            messages[sequence] = message
            sample_index[sequence] = sample
            previous_timestamp = timestamp

        if not checks["published_messages_valid"]:
            return result()

        expected_pairs = {
            (sequence, recipient)
            for sequence in messages
            for recipient in recipients
        }

        def index_records(records, check):

            indexed = {}

            for record in records:

                pair = (
                    record.get("sequence"),
                    record.get("recipient")
                )

                if pair in indexed:

                    fail(
                        check,
                        "Duplicate evidence record.",
                        sequence=pair[0],
                        recipient=pair[1]
                    )

                indexed[pair] = record

            for sequence, recipient in (
                expected_pairs - set(indexed)
            ):

                fail(
                    check,
                    "Missing evidence record.",
                    sequence=sequence,
                    recipient=recipient
                )

            for sequence, recipient in (
                set(indexed) - expected_pairs
            ):

                fail(
                    check,
                    "Unexpected evidence record.",
                    sequence=sequence,
                    recipient=recipient
                )

            return indexed

        deliveries = index_records(
            communication_history,
            "communication_evidence_complete"
        )

        decisions = index_records(
            defense_history,
            "defense_evidence_complete"
        )

        if not (
            checks["communication_evidence_complete"]
            and checks["defense_evidence_complete"]
        ):

            return result()

        histories = {
            recipient: []
            for recipient in recipients
        }

        previous_decision_times = {
            recipient: -1
            for recipient in recipients
        }

        for sequence in sorted(messages):

            published = messages[sequence]

            updates = sample_index[sequence].get(
                "follower_updates", {}
            )

            if set(updates) != recipients:

                fail(
                    "command_evidence_consistent",
                    "Incorrect follower update identities.",
                    sequence=sequence
                )

            for recipient in sorted(recipients):

                pair = (sequence, recipient)

                delivery = deliveries[pair]
                record = decisions[pair]

                delivered = delivery.get("delivered")

                if (
                    type(delivered) is not bool
                    or delivery.get("sender") != leader_name
                ):

                    fail(
                        "message_availability_correct",
                        "Invalid delivery evidence.",
                        sequence,
                        recipient
                    )

                    continue

                expected_message = (
                    {
                        **published,
                        "recipient": recipient
                    }
                    if delivered
                    else None
                )

                if (
                    record.get("message_received")
                    is not delivered
                    or "received_message" not in record
                    or not self.equivalent(
                        expected_message,
                        record.get("received_message")
                    )
                ):

                    fail(
                        "message_availability_correct",
                        "Received message contradicts delivery evidence.",
                        sequence,
                        recipient,
                        expected_message,
                        record.get("received_message")
                    )

                now = record.get("timestamp")
                delivery_time = delivery.get("timestamp")

                valid_times = all(
                    isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and isfinite(value)
                    for value in (now, delivery_time)
                )

                if (
                    not valid_times
                    or not (
                        published["timestamp"]
                        <= delivery_time
                        <= now
                    )
                    or now <= previous_decision_times[recipient]
                    or (
                        sequence + 1 in messages
                        and now > messages[
                            sequence + 1
                        ]["timestamp"]
                    )
                ):

                    fail(
                        "decision_timing_correct",
                        "Invalid decision timestamp.",
                        sequence,
                        recipient
                    )

                    continue

                previous_decision_times[recipient] = now

                expected = self.reconstruct(
                    configuration,
                    recipient,
                    expected_message,
                    now,
                    histories[recipient]
                )

                actual = record.get("decision")

                if not self.equivalent(expected, actual):

                    fail(
                        "defense_decisions_correct",
                        "Recorded decision differs from reconstruction.",
                        sequence,
                        recipient,
                        expected,
                        actual
                    )

                update = updates.get(recipient, {})

                if (
                    update.get("vehicle_name") != recipient
                    or update.get("message_received") is not delivered
                    or not self.equivalent(
                        expected,
                        update.get("defense_decision")
                    )
                ):

                    fail(
                        "command_evidence_consistent",
                        "Follower update contradicts defense decision.",
                        sequence,
                        recipient
                    )

                if expected["status"] == "hold":

                    expected_status = (
                        "defense_hold"
                        if delivered
                        else "message_unavailable"
                    )

                    if (
                        update.get("command_attempted") is not False
                        or update.get("command_success") is not None
                        or update.get("success") is not False
                        or update.get("target") is not None
                        or update.get("status") != expected_status
                        or update.get("command") is not None
                    ):

                        fail(
                            "command_evidence_consistent",
                            "Hold decision produced inconsistent command evidence.",
                            sequence,
                            recipient
                        )

                else:

                    command = update.get("command") or {}
                    target = update.get("target") or {}
                    command_target = command.get("target") or {}

                    command_success = command.get("success")

                    expected_status = (
                        "target_updated"
                        if command_success is True
                        else "command_failed"
                    )

                    target_valid = all(
                        key in target
                        and isinstance(target[key], (int, float))
                        and not isinstance(target[key], bool)
                        and isfinite(target[key])
                        and self.equivalent(
                            target[key],
                            command_target.get(key)
                        )
                        for key in self.POSITION_KEYS
                    )

                    if (
                        update.get("command_attempted") is not True
                        or update.get("sequence") != sequence
                        or type(command_success) is not bool
                        or update.get("command_success") is not command_success
                        or update.get("success") is not command_success
                        or update.get("status") != expected_status
                        or command.get("action") != "set_position_target"
                        or not target_valid
                    ):

                        fail(
                            "command_evidence_consistent",
                            "Inconsistent position command evidence.",
                            sequence,
                            recipient
                        )

        return result()
