
from copy import deepcopy

import pytest

from verification.scientific_evidence_verifier import (
    ScientificEvidenceVerifier
)


def position(north=0, east=0, down=0):

    return {
        "north_m": float(north),
        "east_m": float(east),
        "down_m": float(down)
    }


def make_evidence():

    baselines = {
        "leader": {
            "px4_position": position(),
            "gazebo_position": {
                "x": 5.0,
                "y": 0.0,
                "z": 0.0
            }
        },
        "follower": {
            "px4_position": position(
                0.2, 0.1, -0.1
            ),
            "gazebo_position": {
                "x": 0.0,
                "y": 0.0,
                "z": 0.0
            }
        }
    }

    offsets = {
        "leader": position(),
        "follower": position(east=-5)
    }

    samples = []
    communication = []
    history = []

    for sequence in range(1, 6):

        timestamp = float(sequence)

        message = {
            "sender": "leader",
            "sequence": sequence,
            "timestamp": timestamp,
            "position": position(
                sequence, 5, -5
            )
        }

        delivered = sequence <= 2
        now = timestamp + 0.1

        if delivered:

            status = "received"
            reason = "fresh_message"
            estimate = position(sequence, 5, -5)
            sources = [sequence]
            age = 0.1

        elif sequence < 5:

            status = "predicted"
            reason = "constant_velocity_prediction"
            estimate = position(
                sequence + 0.1, 5, -5
            )
            sources = [1, 2]
            age = now - 2.0

        else:

            status = "hold"
            reason = "prediction_horizon_exceeded"
            estimate = None
            sources = [1, 2]
            age = now - 2.0

        decision = {
            "defense": "predictive",
            "recipient": "follower",
            "status": status,
            "position": estimate,
            "reason": reason,
            "message_age_seconds": age,
            "source_sequences": sources
        }

        history.append({
            "recipient": "follower",
            "sequence": sequence,
            "timestamp": now,
            "message_received": delivered,
            "received_message": (
                {
                    **deepcopy(message),
                    "recipient": "follower"
                }
                if delivered
                else None
            ),
            "decision": deepcopy(decision)
        })

        communication.append({
            "sender": "leader",
            "recipient": "follower",
            "sequence": sequence,
            "timestamp": timestamp + 0.05,
            "delivered": delivered
        })

        if status == "hold":

            update = {
                "vehicle_name": "follower",
                "success": False,
                "message_received": False,
                "command_attempted": False,
                "command_success": None,
                "status": "message_unavailable",
                "target": None,
                "defense_decision": deepcopy(decision)
            }

        else:

            target = position(
                estimate["north_m"] + 0.2,
                0.1,
                -5.1
            )

            update = {
                "vehicle_name": "follower",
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

        samples.append({
            "message": message,
            "leader_position": deepcopy(
                message["position"]
            ),
            "follower_updates": {
                "follower": update
            }
        })

    metrics = {
        "total_decisions": 5,
        "received_decisions": 2,
        "prediction_decisions": 2,
        "hold_decisions": 1,
        "missing_messages": 3,
        "predictions_during_loss": 2,
        "holds_during_loss": 1,
        "prediction_coverage": 2 / 3,
        "fallback_reasons": {
            "prediction_horizon_exceeded": 1
        },
        "recipients": {
            "follower": {
                "total_decisions": 5,
                "received_decisions": 2,
                "prediction_decisions": 2,
                "hold_decisions": 1,
                "missing_messages": 3,
                "predictions_during_loss": 2
            }
        }
    }

    return {
        "configuration": {
            "name": "predictive",
            "max_prediction_seconds": 3.0,
            "max_speed_m_s": 3.0,
            "max_observation_gap_seconds": 3.0
        },
        "samples": samples,
        "communication_history": communication,
        "defense_history": history,
        "expected_recipients": ["follower"],
        "leader_name": "leader",
        "baselines": baselines,
        "formation_offsets": offsets,
        "defense_metrics": metrics
    }


def verify(evidence):

    return ScientificEvidenceVerifier().verify(
        **evidence
    )


def test_valid_scientific_evidence():

    result = verify(make_evidence())

    assert result["success"] is True


def test_all_verification_layers_pass():

    result = verify(make_evidence())

    for layer in (
        "behavior_verification",
        "target_verification",
        "metric_verification"
    ):

        assert result[layer]["success"] is True


def test_target_and_hold_counts():

    result = verify(make_evidence())

    targets = result["target_verification"]

    assert targets["targets_checked"] == 4
    assert targets["holds_checked"] == 1


def test_verification_preserves_evidence():

    evidence = make_evidence()
    original = deepcopy(evidence)

    verify(evidence)

    assert evidence == original


def test_independent_formation_offsets():

    evidence = make_evidence()

    actual = (
        ScientificEvidenceVerifier()
        .reconstruct_offsets(
            evidence["baselines"],
            "leader"
        )
    )

    assert actual == evidence["formation_offsets"]


def test_coordinate_transformation():

    evidence = make_evidence()

    actual = (
        ScientificEvidenceVerifier()
        .reconstruct_target(
            position(3.1, 5, -5),
            "follower",
            evidence["baselines"],
            evidence["formation_offsets"]
        )
    )

    assert actual == pytest.approx(
        position(3.3, 0.1, -5.1)
    )


def test_consistently_wrong_target_rejected():

    evidence = make_evidence()

    update = evidence["samples"][2][
        "follower_updates"
    ]["follower"]

    update["target"]["north_m"] = 999.0

    update["command"]["target"][
        "north_m"
    ] = 999.0

    result = verify(evidence)

    assert result["behavior_verification"][
        "success"
    ] is True

    assert result["target_verification"][
        "success"
    ] is False

    assert result["success"] is False


def test_incorrect_formation_offset():

    evidence = make_evidence()

    evidence["formation_offsets"]["follower"][
        "east_m"
    ] = -10.0

    result = verify(evidence)

    assert result["target_verification"][
        "formation_offsets_correct"
    ] is False


def test_incorrect_yaw_rejected():

    evidence = make_evidence()

    evidence["samples"][0][
        "follower_updates"
    ]["follower"]["command"]["target"][
        "yaw_deg"
    ] = 90.0

    result = verify(evidence)

    assert result["target_verification"][
        "success"
    ] is False


@pytest.mark.parametrize(
    "metric,value",
    [
        ("total_decisions", 999),
        ("prediction_decisions", 0),
        ("prediction_coverage", 1.0),
        ("missing_messages", 0),
        ("holds_during_loss", 0),
        ("fallback_reasons", {})
    ]
)
def test_incorrect_metrics_rejected(
    metric,
    value
):

    evidence = make_evidence()

    evidence["defense_metrics"][metric] = value

    result = verify(evidence)

    assert result["success"] is False

    assert result["metric_verification"][
        "success"
    ] is False


def test_incorrect_recipient_metrics():

    evidence = make_evidence()

    evidence["defense_metrics"]["recipients"][
        "follower"
    ]["prediction_decisions"] = 999

    result = verify(evidence)

    assert result["metric_verification"][
        "success"
    ] is False


def test_missing_metric_rejected():

    evidence = make_evidence()

    del evidence["defense_metrics"][
        "prediction_coverage"
    ]

    result = verify(evidence)

    assert result["metric_verification"][
        "success"
    ] is False


def test_unexpected_metric_rejected():

    evidence = make_evidence()

    evidence["defense_metrics"][
        "unknown_metric"
    ] = 100

    result = verify(evidence)

    assert result["metric_verification"][
        "success"
    ] is False


def test_missing_baseline_handled():

    evidence = make_evidence()

    del evidence["baselines"]["follower"]

    result = verify(evidence)

    assert result["success"] is False
    assert result["error"] is not None


def test_invalid_baseline_number_handled():

    evidence = make_evidence()

    evidence["baselines"]["follower"][
        "gazebo_position"
    ]["x"] = float("nan")

    result = verify(evidence)

    assert result["success"] is False
    assert result["error"] is not None


def test_malformed_sample_handled():

    evidence = make_evidence()

    evidence["samples"][0] = None

    result = verify(evidence)

    assert result["success"] is False
    assert result["error"] is not None


def test_failed_behavior_blocks_later_checks():

    evidence = make_evidence()

    evidence["defense_history"][2][
        "decision"
    ]["source_sequences"] = [2, 3]

    result = verify(evidence)

    assert result["success"] is False

    assert result["target_verification"] is None
    assert result["metric_verification"] is None


def test_no_missing_messages_coverage():

    evidence = make_evidence()

    history = evidence["defense_history"][:2]

    metrics = (
        ScientificEvidenceVerifier()
        .reconstruct_metrics(history)
    )

    assert metrics["missing_messages"] == 0
    assert metrics["prediction_coverage"] is None


def test_duplicate_expected_recipients():

    evidence = make_evidence()

    evidence["expected_recipients"] = [
        "follower",
        "follower"
    ]

    result = verify(evidence)

    assert result["success"] is False
    assert result["error"] is not None
