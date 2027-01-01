
from copy import deepcopy

import pytest

from verification.defense_behavior_verifier import (
    DefenseBehaviorVerifier
)


def position(north):

    return {
        "north_m": float(north),
        "east_m": 0.0,
        "down_m": -5.0
    }


def make_evidence():

    configuration = {
        "name": "predictive",
        "max_prediction_seconds": 3.0,
        "max_speed_m_s": 3.0,
        "max_observation_gap_seconds": 3.0
    }

    samples = []
    communication = []
    decisions = []

    for sequence in range(1, 5):

        recipient = "x500_0"

        timestamp = float(sequence)

        message = {
            "sender": "x500_1",
            "sequence": sequence,
            "timestamp": timestamp,
            "position": position(sequence)
        }

        delivered = sequence <= 2

        received = (
            {
                **message,
                "recipient": recipient
            }
            if delivered
            else None
        )

        now = timestamp + 0.1

        if delivered:

            decision = {
                "defense": "predictive",
                "recipient": recipient,
                "status": "received",
                "position": position(sequence),
                "reason": "fresh_message",
                "message_age_seconds": 0.1,
                "source_sequences": [sequence]
            }

        else:

            decision = {
                "defense": "predictive",
                "recipient": recipient,
                "status": "predicted",
                "position": position(sequence + 0.1),
                "reason": "constant_velocity_prediction",
                "message_age_seconds": now - 2.0,
                "source_sequences": [1, 2]
            }

        communication.append({
            "sender": "x500_1",
            "recipient": recipient,
            "sequence": sequence,
            "timestamp": timestamp + 0.05,
            "delivered": delivered
        })

        decisions.append({
            "recipient": recipient,
            "sequence": sequence,
            "timestamp": now,
            "message_received": delivered,
            "received_message": received,
            "decision": deepcopy(decision)
        })

        target = deepcopy(decision["position"])

        samples.append({
            "message": deepcopy(message),
            "leader_position": position(sequence),
            "follower_updates": {
                recipient: {
                    "vehicle_name": recipient,
                    "success": True,
                    "message_received": delivered,
                    "command_attempted": True,
                    "command_success": True,
                    "status": "target_updated",
                    "sequence": sequence,
                    "target": target,
                    "command": {
                        "success": True,
                        "action": "set_position_target",
                        "target": {
                            **target,
                            "yaw_deg": 0.0
                        }
                    },
                    "defense_decision": deepcopy(decision)
                }
            }
        })

    return {
        "configuration": configuration,
        "samples": samples,
        "communication_history": communication,
        "defense_history": decisions,
        "expected_recipients": ["x500_0"],
        "leader_name": "x500_1"
    }


def verify(evidence):

    return DefenseBehaviorVerifier().verify(
        **evidence
    )


def test_valid_predictive_evidence():

    result = verify(make_evidence())

    assert result["success"] is True
    assert all(result["checks"].values())
    assert result["mismatches"] == []


def test_verification_does_not_modify_evidence():

    evidence = make_evidence()

    original = deepcopy(evidence)

    verify(evidence)

    assert evidence == original


@pytest.mark.parametrize(
    "field, value, expected_check",
    [
        (
            "source_sequences",
            [2, 3],
            "defense_decisions_correct"
        ),
        (
            "position",
            position(999),
            "defense_decisions_correct"
        ),
        (
            "message_age_seconds",
            0.0,
            "defense_decisions_correct"
        ),
        (
            "reason",
            "fresh_message",
            "defense_decisions_correct"
        ),
        (
            "status",
            "received",
            "defense_decisions_correct"
        ),
        (
            "defense",
            "none",
            "defense_decisions_correct"
        )
    ]
)
def test_corrupted_prediction(
    field,
    value,
    expected_check
):

    evidence = make_evidence()

    evidence["defense_history"][2][
        "decision"
    ][field] = value

    result = verify(evidence)

    assert result["success"] is False
    assert result["checks"][expected_check] is False


def test_missing_defense_decision():

    evidence = make_evidence()

    evidence["defense_history"].pop()

    result = verify(evidence)

    assert result["success"] is False

    assert result["checks"][
        "defense_evidence_complete"
    ] is False


def test_duplicate_defense_decision():

    evidence = make_evidence()

    evidence["defense_history"].append(
        deepcopy(evidence["defense_history"][0])
    )

    result = verify(evidence)

    assert result["checks"][
        "defense_evidence_complete"
    ] is False


def test_missing_communication_record():

    evidence = make_evidence()

    evidence["communication_history"].pop()

    result = verify(evidence)

    assert result["checks"][
        "communication_evidence_complete"
    ] is False


def test_duplicate_communication_record():

    evidence = make_evidence()

    evidence["communication_history"].append(
        deepcopy(evidence["communication_history"][0])
    )

    result = verify(evidence)

    assert result["checks"][
        "communication_evidence_complete"
    ] is False


def test_dropped_message_cannot_be_received():

    evidence = make_evidence()

    record = evidence["defense_history"][2]

    record["message_received"] = True

    record["received_message"] = {
        **evidence["samples"][2]["message"],
        "recipient": "x500_0"
    }

    result = verify(evidence)

    assert result["checks"][
        "message_availability_correct"
    ] is False


def test_received_payload_must_match_publication():

    evidence = make_evidence()

    evidence["defense_history"][0][
        "received_message"
    ]["position"] = position(999)

    result = verify(evidence)

    assert result["checks"][
        "message_availability_correct"
    ] is False


def test_decision_cannot_precede_delivery():

    evidence = make_evidence()

    evidence["defense_history"][2][
        "timestamp"
    ] = 2.5

    result = verify(evidence)

    assert result["checks"][
        "decision_timing_correct"
    ] is False


def test_prediction_horizon_enforced():

    evidence = make_evidence()

    evidence["configuration"][
        "max_prediction_seconds"
    ] = 1.0

    result = verify(evidence)

    assert result["checks"][
        "defense_decisions_correct"
    ] is False


def test_speed_limit_enforced():

    evidence = make_evidence()

    evidence["configuration"][
        "max_speed_m_s"
    ] = 0.5

    result = verify(evidence)

    assert result["checks"][
        "defense_decisions_correct"
    ] is False


def test_observation_gap_enforced():

    evidence = make_evidence()

    evidence["configuration"][
        "max_observation_gap_seconds"
    ] = 0.5

    result = verify(evidence)

    assert result["checks"][
        "defense_decisions_correct"
    ] is False


def test_command_target_mismatch():

    evidence = make_evidence()

    evidence["samples"][2][
        "follower_updates"
    ]["x500_0"]["command"]["target"][
        "north_m"
    ] = 999.0

    result = verify(evidence)

    assert result["checks"][
        "command_evidence_consistent"
    ] is False


def test_command_decision_mismatch():

    evidence = make_evidence()

    evidence["samples"][2][
        "follower_updates"
    ]["x500_0"]["defense_decision"][
        "position"
    ] = position(999)

    result = verify(evidence)

    assert result["checks"][
        "command_evidence_consistent"
    ] is False


def test_unsupported_defense_rejected():

    evidence = make_evidence()

    evidence["configuration"]["name"] = "unknown"

    result = verify(evidence)

    assert result["checks"][
        "supported_configuration"
    ] is False


def test_empty_evidence_rejected():

    evidence = make_evidence()

    evidence["samples"] = []
    evidence["defense_history"] = []
    evidence["communication_history"] = []

    result = verify(evidence)

    assert result["success"] is False
