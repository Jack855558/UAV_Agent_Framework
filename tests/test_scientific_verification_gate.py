
from copy import deepcopy
from unittest.mock import Mock

import pytest

from verification.scientific_verification_gate import (
    ScientificVerificationGate
)


def make_results():

    return {
        "experiment_valid": True,
        "stages": {
            "landing": {
                "success": True
            },
            "offboard_stop": {
                "success": True
            }
        },
        "mission_performance": {
            "success": False,
            "checks": {
                "destinations": False
            }
        },
        "partial_samples": [],
        "communication_history": [],
        "defense_history": [],
        "formation_offsets": {},
        "defense_metrics": {}
    }


def make_verification(success=True):

    return {
        "success": success,
        "behavior_verification": {
            "success": success
        },
        "target_verification": {
            "success": success
        },
        "metric_verification": {
            "success": success
        },
        "error": (
            None if success
            else "Scientific mismatch."
        )
    }


def evaluate(results, verifier):

    return ScientificVerificationGate(
        verifier=verifier
    ).evaluate(
        results=results,
        defense_configuration={
            "name": "predictive",
            "max_prediction_seconds": 3.0,
            "max_speed_m_s": 3.0,
            "max_observation_gap_seconds": 3.0
        },
        baselines={
            "leader": {},
            "follower_1": {},
            "follower_2": {}
        },
        leader_name="leader"
    )


def test_successful_verification_preserves_validity():

    results = make_results()

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(True)
    )

    evaluate(results, verifier)

    assert results["experiment_valid"] is True


def test_failed_verification_invalidates_experiment():

    results = make_results()

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(False)
    )

    evaluate(results, verifier)

    assert results["experiment_valid"] is False


def test_cannot_restore_invalid_experiment():

    results = make_results()

    results["experiment_valid"] = False

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(True)
    )

    evaluate(results, verifier)

    assert results["experiment_valid"] is False


def test_poor_performance_remains_valid():

    results = make_results()

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(True)
    )

    evaluate(results, verifier)

    assert results["experiment_valid"] is True

    assert results["mission_performance"][
        "success"
    ] is False


def test_failed_verification_preserves_performance():

    results = make_results()

    results["mission_performance"]["success"] = True

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(False)
    )

    evaluate(results, verifier)

    assert results["experiment_valid"] is False

    assert results["mission_performance"][
        "success"
    ] is True


def test_full_report_saved():

    results = make_results()

    verifier = Mock()

    report = make_verification(True)

    verifier.verify.return_value = report

    evaluate(results, verifier)

    assert results["scientific_verification"] == report


def test_stage_summary_saved():

    results = make_results()

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(True)
    )

    evaluate(results, verifier)

    assert results["stages"][
        "scientific_verification"
    ] == {
        "success": True,
        "error": None
    }


def test_landing_evidence_preserved():

    results = make_results()

    original = deepcopy(results["stages"])

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(False)
    )

    evaluate(results, verifier)

    assert results["stages"]["landing"] == (
        original["landing"]
    )

    assert results["stages"]["offboard_stop"] == (
        original["offboard_stop"]
    )


def test_verifier_exception_handled():

    results = make_results()

    verifier = Mock()

    verifier.verify.side_effect = RuntimeError(
        "Verifier failure."
    )

    report = evaluate(results, verifier)

    assert report["success"] is False
    assert results["experiment_valid"] is False

    assert "Verifier failure." in report["error"]


@pytest.mark.parametrize(
    "field",
    [
        "partial_samples",
        "communication_history",
        "defense_history",
        "formation_offsets",
        "defense_metrics"
    ]
)
def test_missing_evidence_invalidates_experiment(
    field
):

    results = make_results()

    del results[field]

    verifier = Mock()

    report = evaluate(results, verifier)

    assert report["success"] is False
    assert results["experiment_valid"] is False
    assert field in report["error"]

    verifier.verify.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        None,
        {},
        {"success": "true"}
    ]
)
def test_invalid_verifier_response(response):

    results = make_results()

    verifier = Mock()

    verifier.verify.return_value = response

    report = evaluate(results, verifier)

    assert report["success"] is False
    assert results["experiment_valid"] is False


def test_requested_configuration_used():

    results = make_results()

    results["defense_configuration"] = {
        "name": "none"
    }

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(True)
    )

    evaluate(results, verifier)

    arguments = verifier.verify.call_args.kwargs

    assert arguments["configuration"]["name"] == (
        "predictive"
    )


def test_expected_recipients_used():

    results = make_results()

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(True)
    )

    evaluate(results, verifier)

    arguments = verifier.verify.call_args.kwargs

    assert arguments["expected_recipients"] == [
        "follower_1",
        "follower_2"
    ]


def test_original_evidence_preserved():

    results = make_results()

    original = deepcopy(results)

    verifier = Mock()

    verifier.verify.return_value = (
        make_verification(False)
    )

    evaluate(results, verifier)

    for field in (
        "partial_samples",
        "communication_history",
        "defense_history",
        "formation_offsets",
        "defense_metrics",
        "mission_performance"
    ):

        assert results[field] == original[field]
